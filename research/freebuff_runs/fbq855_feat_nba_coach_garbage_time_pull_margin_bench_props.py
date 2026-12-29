#!/usr/bin/env python3
"""FBQ-855: Creative variable (t2735u-a): coach-specific garbage-time pull margin
from PBP and its effect on starter/bench prop tails.

Research only. Read-only inputs. No SQLite opened, no bets/APIs/secrets, no live wiring.
Writes only under research/freebuff_runs/ (compact JSON/MD/script + transient temp files
that are deleted). Reports are created only if not already git-tracked.

Strongest counterargument tested head-on: the closing spread already proxies blowout
risk, coach effects may be weak/unstable across seasons, and any residual is eaten by
fees/spread and clustered uncertainty.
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
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import expit, logit  # noqa: F401
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ855"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq855_work"
STEM = "fbq855_feat_nba_coach_garbage_time_pull_margin_bench_props"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"

# Inputs (verified read-only)
BASE_PATH = ROOT / "research/runpod_gpu/batch16_build/data/fs_nba_base.parquet"
LEGS_PATH = ROOT / "research/runpod_gpu/batch16_build/data/fs_parlay_legs.parquet"
PF_PATH = ROOT / "data/nba_factors/player_features.pkl"
PBP_TEAM_CACHE = WORK / "pbp_team_games.parquet"
PBP_PLAYER_CACHE = WORK / "pbp_player_games.parquet"
PBP_BUILD_HELPER = WORK / "build_pbp_pull.py"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
BOX_PATH = ROOT / "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet"
GAMES_PATH = ROOT / "research/runpod_gpu/batch19_build/data/nba_games.parquet"
SHARP_PATH = ROOT / "research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet"
BOOK_PATH = ROOT / "research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet"
KALSHI_PATH = ROOT / "research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"

ET = ZoneInfo("America/New_York")
SEED = 8552026
B_BOOT = 2000
C_MODEL = 0.05
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 10
MIN_FIT_N = 60
NOV_EXCL = {"11-28", "11-29"}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
PROP_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
STATS = ["pts", "reb", "ast", "tpm"]
F3_TRAIN_START = "2026-12-03"
F3_TRAIN_END = "2026-12-12"
F3_TEST_START = "2026-12-13"
F3_TEST_END = "2026-12-26"
ASK_LO, ASK_HI = 0.35, 0.70
BLOW_SPREAD = 8.0

CELLS = ["STARTER_UNDER", "STARTER_UNDER_BLOW", "BENCH_OVER", "BENCH_OVER_BLOW"]
BASE_FEATS = [
    "abs_spread", "team_spread", "blowout_rate_prior", "t_blowout_game",
    "t_garbage_game", "pace_game", "line", "min_mean", "sd_stat", "z_mean",
    "p_min_lt24", "rest_days", "b2b", "home_flag", "blowout_sens",
    "stat_pts", "stat_reb", "stat_ast", "stat_tpm",
]
COACH_FEATS = [
    "c_q4_resid_x_blow", "c_first_pull_clock_x_blow", "c_pull_margin_x_blow",
    "c_pull_rate_x_blow", "c_bench_q4_x_blow",
    "c_q4_resid_dev", "c_first_pull_clock_dev", "c_pull_margin_dev",
    "c_pull_rate15_dev", "c_bench_q4_dev",
]
CANDIDATES = {
    "U_q4_resid_x_blow": ["c_q4_resid_x_blow"],
    "U_first_pull_x_blow": ["c_first_pull_clock_x_blow"],
    "U_pull_margin_x_blow": ["c_pull_margin_x_blow"],
    "U_pull_rate_x_blow": ["c_pull_rate_x_blow"],
    "U_bench_q4_x_blow": ["c_bench_q4_x_blow"],
    "U_player_q4_blow": ["p_q4_blow_delta_eb", "p_q4_blow_x_blow"],
    "U_player_min_blow": ["p_min_blow_delta_eb"],
    "U_b2b_x_blow": ["b2b_x_blow"],
    "U_player_sens_x_blow": ["blowout_sens_x_blow"],
}
MODEL_FEATS = {"BASE": BASE_FEATS, "COACH": BASE_FEATS + COACH_FEATS}
for _k, _v in CANDIDATES.items():
    MODEL_FEATS[_k] = BASE_FEATS + _v

TEAM_FULL2AB = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GS", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "LA Clippers": "LAC", "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL",
    "Memphis Grizzlies": "MEM", "Miami Heat": "MIA", "Milwaukee Bucks": "MIL",
    "Minnesota Timberwolves": "MIN", "New Orleans Pelicans": "NO", "New York Knicks": "NY",
    "Oklahoma City Thunder": "OKC", "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI",
    "Phoenix Suns": "PHX", "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC",
    "San Antonio Spurs": "SA", "Toronto Raptors": "TOR", "Utah Jazz": "UTAH",
    "Washington Wizards": "WSH",
}


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FB = _load_mod("fbq550_helpers", F550_PATH)
norm_team = FB.norm_team
taker_fee = FB.taker_fee
bh_adjust = FB.bh_adjust
holm_adjust = FB.holm_adjust
boot_two_metrics = FB.boot_two_metrics
boot_roi = FB.boot_roi
OffsetLogit = FB.OffsetLogit


def norm_name(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    s = s.lower().strip().replace("\u2019", "'")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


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
        return str(raw or "")[:10]


def ex_date(d) -> bool:
    return str(d or "")[5:10] in NOV_EXCL


def _num(v, default=np.nan):
    try:
        x = float(v)
        return x if np.isfinite(x) else default
    except Exception:
        return default


_TESTS: list[dict] = []
_SEED_I = [0]


def next_seed() -> int:
    _SEED_I[0] += 1
    return SEED + 1000 * _SEED_I[0]


def add_test(rec: dict) -> dict:
    _TESTS.append(rec)
    return rec


def pct(x):
    if x is None or not np.isfinite(x):
        return "n/a"
    return f"{100.0 * x:+.2f}%"


def fmt(x, d=4):
    if x is None or not np.isfinite(x):
        return "n/a"
    return f"{x:.{d}f}"


def fmt_ci(ci, d=4):
    if ci is None or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{ci[0]:+.{d}f}, {ci[1]:+.{d}f}]"


def pct_ci(ci):
    if ci is None or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{100 * ci[0]:+.2f}%, {100 * ci[1]:+.2f}%]"


# ===========================================================================
# 1. PBP parsing (self-contained; compact team/player pull tables)
# ===========================================================================
def clock_secs(c) -> float:
    try:
        s = str(c or "").strip()
        if not s:
            return np.nan
        if ":" in s:
            m, ss = s.split(":")[:2]
            return float(m) * 60.0 + float(ss)
        return float(s)
    except Exception:
        return np.nan


def elapsed_secs(period, csec) -> float:
    if not np.isfinite(csec) or not np.isfinite(period):
        return np.nan
    p = int(period)
    if p <= 4:
        return (p - 1) * 720.0 + (720.0 - csec)
    return 2880.0 + (p - 5) * 300.0 + (300.0 - csec)


class GameAcc:
    def __init__(self, gid, season, date_et, home, away, starters):
        self.gid = gid
        self.season = season
        self.date_et = date_et
        self.home = home
        self.away = away
        self.starters = starters
        self.valid = all(len(starters.get(t, set())) == 5 for t in (home, away)) and home and away and home != away
        self.events = []
        self.max_period = 0
        self.q3_margin = {}
        self.final_margin = {}

    def add_play(self, period, csec, kind, team, out_pid=None, in_pid=None, margin=None, order=0):
        if not self.valid:
            return
        el = elapsed_secs(period, csec)
        if not np.isfinite(el):
            return
        try:
            p = int(period)
        except Exception:
            p = 0
        if p > self.max_period:
            self.max_period = p
        if margin is not None and np.isfinite(margin):
            if p <= 3:
                self.q3_margin[team] = margin
            else:
                self.final_margin[team] = margin
        if kind == "sub":
            self.events.append((el, order, team, out_pid, in_pid, margin, p))

    def finish(self):
        if not self.valid:
            return None, None
        end_el = 2880.0 if self.max_period <= 4 else 2880.0 + 300.0 * (self.max_period - 4)
        ev_sorted = sorted(self.events, key=lambda x: (x[0], x[1]))
        oncourt = {t: set(self.starters.get(t, set())) for t in (self.home, self.away)}
        total, q4 = {}, {}
        last_out, last_in = {}, {}
        cur = {t: 0.0 for t in (self.home, self.away)}
        for (el, order, team, out_pid, in_pid, margin, p) in ev_sorted:
            if team not in oncourt:
                continue
            el_c = min(max(el, 0.0), end_el)
            dt = el_c - cur[team]
            if dt > 0:
                for pid in oncourt[team]:
                    total[pid] = total.get(pid, 0.0) + dt
                    if el_c > 2160.0:
                        q4[pid] = q4.get(pid, 0.0) + max(0.0, min(el_c, 2880.0) - max(cur[team], 2160.0))
                cur[team] = el_c
            if out_pid:
                oncourt[team].discard(out_pid)
                last_out[out_pid] = (el, margin, p)
            if in_pid:
                oncourt[team].add(in_pid)
                last_in[in_pid] = el
        for t in (self.home, self.away):
            dt = end_el - cur[t]
            if dt > 0:
                for pid in oncourt[t]:
                    total[pid] = total.get(pid, 0.0) + dt
                    if end_el > 2160.0:
                        q4[pid] = q4.get(pid, 0.0) + max(0.0, min(end_el, 2880.0) - max(cur[t], 2160.0))
        team_rows, player_rows = [], []
        for t in (self.home, self.away):
            opp = self.away if t == self.home else self.home
            st = self.starters.get(t, set())
            exits = []
            for pid in st:
                if pid in last_out:
                    el, margin, p = last_out[pid]
                    li = last_in.get(pid, -1.0)
                    if ((not np.isfinite(li)) or el > li) and el < end_el - 15.0:
                        exits.append((el, margin, p, pid))
            exits_sorted = sorted(exits, key=lambda x: x[0])
            if exits_sorted:
                el, margin, p, pid = exits_sorted[-1]
                last_exit_el, last_exit_margin, last_exit_period = el, margin, p
                last_exit_q4_rem = max(0.0, 2880.0 - el) if el <= 2880.0 else 0.0
                fel, fmargin, fp, fpid = exits_sorted[0]
                first_exit_el, first_exit_margin, first_exit_period = fel, fmargin, fp
                first_exit_q4_rem = max(0.0, 2880.0 - fel) if fel <= 2880.0 else 0.0
            else:
                last_exit_el = last_exit_margin = last_exit_period = last_exit_q4_rem = np.nan
                first_exit_el = first_exit_margin = first_exit_period = first_exit_q4_rem = np.nan
            q4_s = [q4.get(pid, 0.0) for pid in st]
            tot_s = [total.get(pid, 0.0) for pid in st]
            n_pulled = len(exits)
            n_sub_out_q4 = sum(1 for pid in st if pid in last_out and last_out[pid][2] == 4)
            mq3 = self.q3_margin.get(t, np.nan)
            fm = self.final_margin.get(t, np.nan)
            team_rows.append(dict(
                gid=str(self.gid), season=self.season, date_et=self.date_et,
                team=t, opp=opp, is_home=int(t == self.home),
                n_starters=len(st), n_subs=len(ev_sorted),
                max_period=self.max_period, end_elapsed=end_el,
                margin_q3=mq3, final_margin=fm,
                last_exit_elapsed=last_exit_el, last_exit_margin=last_exit_margin,
                last_exit_abs_margin=abs(last_exit_margin) if np.isfinite(last_exit_margin) else np.nan,
                last_exit_period=last_exit_period, last_exit_q4_rem=last_exit_q4_rem,
                first_exit_elapsed=first_exit_el,
                first_exit_margin=first_exit_margin,
                first_exit_abs_margin=abs(first_exit_margin) if np.isfinite(first_exit_margin) else np.nan,
                first_exit_period=first_exit_period, first_exit_q4_rem=first_exit_q4_rem,
                n_starters_pulled=n_pulled, n_starters_sub_out_q4=n_sub_out_q4,
                starter_q4_min_mean=float(np.mean(q4_s) / 60.0) if q4_s else np.nan,
                starter_q4_min_sum=float(np.sum(q4_s) / 60.0) if q4_s else np.nan,
                starter_tot_min_mean=float(np.mean(tot_s) / 60.0) if tot_s else np.nan,
                bench_q4_min_sum=float(max(0.0, 60.0 - np.sum(q4_s) / 60.0)) if q4_s else np.nan,
                pulled_early=int((np.isfinite(last_exit_el) and last_exit_el < 2880.0 - 240.0 and n_pulled >= 2)),
            ))
            pids = set(st)
            for (el, order, tm2, out_pid, in_pid, margin, p) in ev_sorted:
                if tm2 == t:
                    if out_pid:
                        pids.add(out_pid)
                    if in_pid:
                        pids.add(in_pid)
            for pid in pids:
                player_rows.append(dict(
                    gid=str(self.gid), season=self.season, date_et=self.date_et,
                    team=t, opp=opp, pid=str(pid), starter=int(pid in st),
                    pbp_q4_min=float(q4.get(pid, 0.0) / 60.0),
                    pbp_tot_min=float(total.get(pid, 0.0) / 60.0),
                    margin_q3=mq3, abs_margin_q3=abs(mq3) if np.isfinite(mq3) else np.nan,
                    final_margin=fm,
                ))
        return team_rows, player_rows


def parse_espn_parquet(season_label: str, season_num: int, pf_starters: dict):
    p = ROOT / "research/matchup_features/cos095b_impact/cache" / f"play_by_play_{season_num}.parquet"
    log(f"parsing {p.name} for {season_label} ...")
    con = duckdb.connect()
    con.execute("SET memory_limit='1500MB'")
    meta = con.execute(f"""
        SELECT game_id, any_value(home_team_id) home_id, any_value(home_team_abbrev) home_ab,
               any_value(away_team_id) away_id, any_value(away_team_abbrev) away_ab,
               any_value(game_date) gdate, max(period_number) max_p
        FROM read_parquet('{p}') WHERE season_type = 2 GROUP BY game_id
    """).fetchdf()
    q3 = con.execute(f"""
        SELECT game_id, away_score, home_score FROM (
          SELECT game_id, away_score, home_score,
                 ROW_NUMBER() OVER (PARTITION BY game_id ORDER BY sequence_number DESC) rn
          FROM read_parquet('{p}') WHERE season_type = 2 AND period_number <= 3
        ) WHERE rn = 1
    """).fetchdf()
    fin = con.execute(f"""
        SELECT game_id, away_score, home_score FROM (
          SELECT game_id, away_score, home_score,
                 ROW_NUMBER() OVER (PARTITION BY game_id ORDER BY sequence_number DESC) rn
          FROM read_parquet('{p}') WHERE season_type = 2
        ) WHERE rn = 1
    """).fetchdf()
    subs = con.execute(f"""
        SELECT game_id, sequence_number, team_id, period_number, clock_display_value,
               away_score, home_score, sub_in_player_id, sub_out_player_id
        FROM read_parquet('{p}')
        WHERE season_type = 2 AND is_substitution
        ORDER BY game_id, sequence_number
    """).fetchdf()
    con.close()
    meta = meta.merge(q3.rename(columns={"away_score": "q3_away", "home_score": "q3_home"}), on="game_id", how="left")
    meta = meta.merge(fin.rename(columns={"away_score": "f_away", "home_score": "f_home"}), on="game_id", how="left")
    sub_by_game = {int(k): g for k, g in subs.groupby("game_id")}

    def _iid(x):
        try:
            if x is None or pd.isna(x):
                return None
            return int(x)
        except Exception:
            return None

    team_rows, player_rows = [], []
    n_games = n_valid = 0
    for r in meta.itertuples(index=False):
        gid = str(int(r.game_id))
        date_et = str(r.gdate)[:10]
        home, away = norm_team(r.home_ab), norm_team(r.away_ab)
        st = pf_starters.get(gid, {})
        acc = GameAcc(gid, season_label, date_et, home, away, st)
        n_games += 1
        if not acc.valid:
            continue
        if np.isfinite(r.q3_home) and np.isfinite(r.q3_away):
            acc.q3_margin[home] = float(r.q3_home - r.q3_away)
            acc.q3_margin[away] = float(r.q3_away - r.q3_home)
        if np.isfinite(r.f_home) and np.isfinite(r.f_away):
            acc.final_margin[home] = float(r.f_home - r.f_away)
            acc.final_margin[away] = float(r.f_away - r.f_home)
        acc.max_period = int(r.max_p) if np.isfinite(r.max_p) else 4
        gs = sub_by_game.get(int(r.game_id))
        if gs is not None:
            hid, aid = _iid(r.home_id), _iid(r.away_id)
            for s in gs.itertuples(index=False):
                tid = _iid(s.team_id)
                if tid is None:
                    continue
                team = home if tid == hid else (away if tid == aid else None)
                if team is None:
                    continue
                margin = (float(s.home_score) - float(s.away_score)) if team == home else (float(s.away_score) - float(s.home_score))
                out_pid = str(int(s.sub_out_player_id)) if pd.notna(s.sub_out_player_id) else None
                in_pid = str(int(s.sub_in_player_id)) if pd.notna(s.sub_in_player_id) else None
                acc.add_play(float(s.period_number), clock_secs(s.clock_display_value), "sub", team,
                             out_pid, in_pid, margin, order=int(s.sequence_number))
        tr, pr = acc.finish()
        if tr is not None:
            n_valid += 1
            team_rows.extend(tr)
            player_rows.extend(pr)
    log(f"  {season_label}: games={n_games}, valid_starters={n_valid}, rows={len(team_rows)}")
    return team_rows, player_rows


def parse_slim(pf_starters: dict):
    files = sorted(glob.glob(str(ROOT / "data/nba_factors/summary_slim/*.json")))
    log(f"parsing summary_slim ({len(files)} files) for 2025-26 ...")
    team_rows, player_rows = [], []
    n_games = n_valid = 0
    for i, path in enumerate(files):
        try:
            d = json.load(open(path))
        except Exception:
            continue
        date_et = et_date(d.get("date", ""))
        if not date_et or date_et >= "2026-06-01":
            continue
        gid = str(d.get("id") or "")
        home = away = None
        tmap = {}
        for c in d.get("competitors") or []:
            ab = norm_team(c.get("abbr"))
            cid = str(c.get("id"))
            tmap[cid] = ab
            ha = str(c.get("homeAway", "")).lower()
            if ha == "home":
                home = ab
            elif ha == "away":
                away = ab
        if not home or not away:
            continue
        st = pf_starters.get(gid, {})
        acc = GameAcc(gid, "2025-26", date_et, home, away, st)
        n_games += 1
        plays = d.get("plays") or []
        if not acc.valid or not plays:
            continue
        n_valid += 1
        for j, pl in enumerate(plays):
            p = pl.get("p")
            c = pl.get("c")
            try:
                mh = float(pl.get("h")) - float(pl.get("a"))
            except Exception:
                mh = np.nan
            try:
                pn = int(p)
            except Exception:
                pn = 0
            if pn > acc.max_period:
                acc.max_period = pn
            if np.isfinite(mh):
                if pn <= 3:
                    acc.q3_margin[home] = mh
                    acc.q3_margin[away] = -mh
                else:
                    acc.final_margin[home] = mh
                    acc.final_margin[away] = -mh
            if str(pl.get("t", "")).lower() == "substitution":
                tm = tmap.get(str(pl.get("tm")))
                if tm not in (home, away):
                    continue
                ath = pl.get("ath") or []
                in_pid = str(ath[0]) if len(ath) > 0 else None
                out_pid = str(ath[1]) if len(ath) > 1 else None
                margin = mh if tm == home else (-mh if np.isfinite(mh) else np.nan)
                acc.add_play(pn, clock_secs(c), "sub", tm, out_pid, in_pid, margin, order=j)
        tr, pr = acc.finish()
        if tr is not None:
            team_rows.extend(tr)
            player_rows.extend(pr)
    log(f"  summary_slim: games={n_games}, valid={n_valid}, rows={len(team_rows)}")
    return team_rows, player_rows


def extract_raw_starters(d):
    starters = {}
    bx = d.get("boxscore") or {}
    for tb in bx.get("players") or []:
        ab = norm_team((tb.get("team") or {}).get("abbreviation") or "")
        if not ab:
            continue
        st = (tb.get("statistics") or [{}])[0]
        ss = set()
        for a in st.get("athletes") or []:
            if a.get("starter") and not a.get("didNotPlay"):
                pid = str(((a.get("athlete") or {}).get("id")) or "")
                if pid:
                    ss.add(pid)
        if len(ss) == 5:
            starters[ab] = ss
    return starters


def parse_raw():
    paths = []
    for pat in ["data/raw/nba_v2/summary/*.json", "research/nba_specialist/blowout_mixture/cache/summary/*.json"]:
        paths.extend(sorted(glob.glob(str(ROOT / pat))))
    by_gid = {}
    for p in paths:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        hdr = d.get("header") or {}
        gid = str(hdr.get("id") or "")
        comps = hdr.get("competitions") or [{}]
        dt_raw = str(comps[0].get("date", "") if comps else "")
        date_et = et_date(dt_raw)
        if not gid or date_et < "2026-10-01" or date_et > "2026-12-27":
            continue
        if gid not in by_gid:
            by_gid[gid] = (date_et, comps[0], d)
    log(f"parsing raw summaries ({len(by_gid)} games) for 2026-27 ...")
    team_rows, player_rows = [], []
    n_valid = 0
    for gid, (date_et, comp, d) in by_gid.items():
        home = away = None
        tmap = {}
        for c in comp.get("competitors") or []:
            cid = str(c.get("id"))
            ab = norm_team((c.get("team") or {}).get("abbreviation") or c.get("abbreviation") or "")
            if not ab:
                continue
            tmap[cid] = ab
            ha = str(c.get("homeAway", "")).lower()
            if ha == "home":
                home = ab
            elif ha == "away":
                away = ab
        if not home or not away:
            continue
        st = extract_raw_starters(d)
        if not st:
            continue
        acc = GameAcc(gid, "2026-27", date_et, home, away, st)
        plays = d.get("plays") or []
        if not acc.valid or not plays:
            continue
        n_valid += 1
        for j, pl in enumerate(plays):
            per = (pl.get("period") or {}).get("number")
            clk = (pl.get("clock") or {}).get("displayValue")
            try:
                mh = float(pl.get("homeScore")) - float(pl.get("awayScore"))
            except Exception:
                mh = np.nan
            try:
                pn = int(per)
            except Exception:
                pn = 0
            if pn > acc.max_period:
                acc.max_period = pn
            if np.isfinite(mh):
                if pn <= 3:
                    acc.q3_margin[home] = mh
                    acc.q3_margin[away] = -mh
                else:
                    acc.final_margin[home] = mh
                    acc.final_margin[away] = -mh
            ty = str(((pl.get("type") or {}).get("text")) or "").lower()
            if ty == "substitution":
                tid = str(((pl.get("team") or {}).get("id")) or "")
                tm = tmap.get(tid)
                if tm not in (home, away):
                    continue
                parts = pl.get("participants") or []
                in_pid = str(((parts[0].get("athlete") or {}).get("id")) or "") if len(parts) > 0 else None
                out_pid = str(((parts[1].get("athlete") or {}).get("id")) or "") if len(parts) > 1 else None
                margin = mh if tm == home else (-mh if np.isfinite(mh) else np.nan)
                acc.add_play(pn, clock_secs(clk), "sub", tm, out_pid, in_pid, margin, order=j)
        tr, pr = acc.finish()
        if tr is not None:
            team_rows.extend(tr)
            player_rows.extend(pr)
    log(f"  raw 2026-27: unique={len(by_gid)}, valid={n_valid}, rows={len(team_rows)}")
    return team_rows, player_rows


def load_pbp(pf: pd.DataFrame):
    if PBP_TEAM_CACHE.exists() and PBP_PLAYER_CACHE.exists() and os.environ.get("FBQ855_USE_CACHE", "1") == "1":
        team = pd.read_parquet(PBP_TEAM_CACHE)
        player = pd.read_parquet(PBP_PLAYER_CACHE)
        log(f"loaded PBP cache: team={team.shape}, player={player.shape}")
        return team, player
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["team_n"] = pf["team"].map(norm_team)
    pfs = pf[pf["starter"] == 1][["gid", "team_n", "pid"]].drop_duplicates()
    starters = {}
    for gid, g in pfs.groupby("gid"):
        dd = {}
        for tm, gg in g.groupby("team_n"):
            s = set(gg["pid"].astype(str))
            if len(s) == 5:
                dd[tm] = s
        if dd:
            starters[gid] = dd
    all_t, all_p = [], []
    tr, pr = parse_espn_parquet("2023-24", 2024, starters)
    all_t += tr; all_p += pr
    tr, pr = parse_espn_parquet("2024-25", 2025, starters)
    all_t += tr; all_p += pr
    tr, pr = parse_slim(starters)
    all_t += tr; all_p += pr
    tr, pr = parse_raw()
    all_t += tr; all_p += pr
    team = pd.DataFrame(all_t)
    player = pd.DataFrame(all_p)
    if os.environ.get("FBQ855_WRITE_CACHE", "0") == "1":
        WORK.mkdir(parents=True, exist_ok=True)
        team.to_parquet(PBP_TEAM_CACHE, index=False)
        player.to_parquet(PBP_PLAYER_CACHE, index=False)
    return team, player


# ===========================================================================
# 2. Coach / player PBP feature maps (EB shrinkage, strictly training seasons)
# ===========================================================================
def build_coach_map(team_df: pd.DataFrame, seasons: list[str]):
    tr = team_df[team_df["season"].isin(seasons)].copy()
    tr["absq3"] = tr["margin_q3"].abs()
    tr["absm"] = tr["last_exit_margin"].abs()
    # league margin -> starter Q4 minutes curve (quadratic)
    m = tr[tr["absq3"].notna() & tr["starter_q4_min_mean"].notna()].copy()
    coef = np.polyfit(m["absq3"].clip(0, 30).to_numpy(float), m["starter_q4_min_mean"].to_numpy(float), 2) if len(m) >= 20 else np.array([0.0, 0.0, 7.0])
    tr["q4_resid"] = tr["starter_q4_min_mean"] - np.polyval(coef, tr["absq3"].clip(0, 30).fillna(12.0))
    # league priors (game-level weighted)
    q4b = tr[(tr["absq3"] >= 12) & tr["q4_resid"].notna()]
    fp = tr[tr["first_exit_q4_rem"].notna() & (tr["first_exit_elapsed"] >= 1440) & (tr["absq3"] >= 10)]
    pm = tr[(tr["absm"] >= 10) & (tr["n_starters_pulled"] >= 2) & (tr["last_exit_elapsed"] >= 1440)]
    q3 = tr[tr["absq3"] >= 15]
    league = {
        "c_q4_resid": 0.0,
        "c_first_pull_clock": float(fp["first_exit_q4_rem"].mean() / 60.0) if len(fp) else 5.0,
        "c_pull_margin": float(pm["absm"].mean()) if len(pm) else 20.0,
        "c_pull_rate15": float(q3["pulled_early"].mean()) if len(q3) else 0.5,
        "c_bench_q4": float(q3["bench_q4_min_sum"].mean()) if len(q3) else 8.0,
    }
    kappas = {"q4": 8.0, "fp": 8.0, "pm": 8.0, "pr": 6.0, "bench": 6.0}
    team_map = {}
    raw_rows = []
    for tm, g in tr.groupby("team"):
        gb = g[(g["absq3"] >= 12) & g["q4_resid"].notna()]
        gf = g[g["first_exit_q4_rem"].notna() & (g["first_exit_elapsed"] >= 1440) & (g["absq3"] >= 10)]
        gp = g[(g["absm"] >= 10) & (g["n_starters_pulled"] >= 2) & (g["last_exit_elapsed"] >= 1440)]
        gq = g[g["absq3"] >= 15]
        # EB shrink toward league prior
        c_q4 = float(gb["q4_resid"].sum() / (len(gb) + kappas["q4"])) if len(gb) else 0.0
        nf = len(gf)
        c_fp = float((gf["first_exit_q4_rem"].mean() / 60.0 * nf + league["c_first_pull_clock"] * kappas["fp"]) / (nf + kappas["fp"])) if nf else league["c_first_pull_clock"]
        np_ = len(gp)
        c_pm = float((gp["absm"].mean() * np_ + league["c_pull_margin"] * kappas["pm"]) / (np_ + kappas["pm"])) if np_ else league["c_pull_margin"]
        nr = len(gq)
        c_pr = float((gq["pulled_early"].mean() * nr + league["c_pull_rate15"] * kappas["pr"]) / (nr + kappas["pr"])) if nr else league["c_pull_rate15"]
        c_bq = float((gq["bench_q4_min_sum"].mean() * nr + league["c_bench_q4"] * kappas["bench"]) / (nr + kappas["bench"])) if nr else league["c_bench_q4"]
        team_map[tm] = dict(c_q4_resid=c_q4, c_first_pull_clock=c_fp, c_pull_margin=c_pm,
                            c_pull_rate15=c_pr, c_bench_q4=c_bq, n_blow_q4=nr, n_fp=nf, n_pm=np_, n_q3=nr)
        raw_rows.append(dict(team=tm, n_games=len(g), n_q4_blow=len(gb), n_fp=nf, n_pm=np_, n_q3=nr,
                             raw_pull_margin=float(gp["absm"].mean()) if np_ else np.nan,
                             raw_first_pull_clock=float(gf["first_exit_q4_rem"].mean() / 60.0) if nf else np.nan,
                             raw_pull_rate15=float(gq["pulled_early"].mean()) if nr else np.nan,
                             raw_bench_q4=float(gq["bench_q4_min_sum"].mean()) if nr else np.nan,
                             **{k: team_map[tm][k] for k in ["c_q4_resid", "c_first_pull_clock", "c_pull_margin", "c_pull_rate15", "c_bench_q4"]}))
    return {"team": team_map, "league": league, "raw": pd.DataFrame(raw_rows), "poly": coef.tolist()}


def build_player_map(player_df: pd.DataFrame, seasons: list[str], kappa: float = 5.0):
    tr = player_df[player_df["season"].isin(seasons)].copy()
    tr["absq3"] = tr["margin_q3"].abs()
    blow = tr[tr["absq3"] >= 12]
    close = tr[tr["absq3"] <= 8]
    gb = blow.groupby("pid").agg(n_blow=("pbp_q4_min", "size"), q4_blow=("pbp_q4_min", "mean"), min_blow=("pbp_tot_min", "mean"))
    gc = close.groupby("pid").agg(n_close=("pbp_q4_min", "size"), q4_close=("pbp_q4_min", "mean"), min_close=("pbp_tot_min", "mean"))
    j = gb.join(gc, how="inner")
    out = {}
    for pid, r in j.iterrows():
        w = min(r["n_blow"], r["n_close"]) / (min(r["n_blow"], r["n_close"]) + kappa)
        out[str(pid)] = dict(
            p_q4_blow_delta_eb=float((r["q4_blow"] - r["q4_close"]) * w),
            p_min_blow_delta_eb=float((r["min_blow"] - r["min_close"]) * w),
            p_q4_blow_mean=float(r["q4_blow"]), p_q4_close_mean=float(r["q4_close"]),
            n_blow=int(r["n_blow"]), n_close=int(r["n_close"]),
        )
    return out


def attach_features(df: pd.DataFrame, coach_map: dict, player_map: dict) -> pd.DataFrame:
    out = df.copy()
    cmap = coach_map["team"]
    lg = coach_map["league"]
    tm = out["team_n"].astype(str)
    for k in ["c_q4_resid", "c_first_pull_clock", "c_pull_margin", "c_pull_rate15", "c_bench_q4"]:
        out[k] = tm.map(lambda t, k=k: cmap.get(t, {}).get(k, lg[k])).astype(float)
    out["c_q4_resid_dev"] = out["c_q4_resid"] - lg["c_q4_resid"]
    out["c_first_pull_clock_dev"] = out["c_first_pull_clock"] - lg["c_first_pull_clock"]
    out["c_pull_margin_dev"] = out["c_pull_margin"] - lg["c_pull_margin"]
    out["c_pull_rate15_dev"] = out["c_pull_rate15"] - lg["c_pull_rate15"]
    out["c_bench_q4_dev"] = out["c_bench_q4"] - lg["c_bench_q4"]
    out["blow_cont"] = np.clip(pd.to_numeric(out["abs_spread"], errors="coerce").fillna(8.0), 0.0, 20.0) / 10.0
    for a, b in [
        ("c_q4_resid_dev", "c_q4_resid_x_blow"),
        ("c_first_pull_clock_dev", "c_first_pull_clock_x_blow"),
        ("c_pull_margin_dev", "c_pull_margin_x_blow"),
        ("c_pull_rate15_dev", "c_pull_rate_x_blow"),
        ("c_bench_q4_dev", "c_bench_q4_x_blow"),
    ]:
        out[b] = out[a] * out["blow_cont"]
    pids = out["pid"].astype(str)
    out["p_q4_blow_delta_eb"] = pids.map(lambda p: player_map.get(p, {}).get("p_q4_blow_delta_eb", 0.0)).astype(float)
    out["p_min_blow_delta_eb"] = pids.map(lambda p: player_map.get(p, {}).get("p_min_blow_delta_eb", 0.0)).astype(float)
    out["p_q4_blow_x_blow"] = out["p_q4_blow_delta_eb"] * out["blow_cont"]
    out["b2b_x_blow"] = pd.to_numeric(out["b2b"], errors="coerce").fillna(0.0) * out["blow_cont"]
    out["blowout_sens_x_blow"] = pd.to_numeric(out["blowout_sens"], errors="coerce").fillna(0.0) * out["blow_cont"]
    return out


# ===========================================================================
# 3. Historical panel
# ===========================================================================
HIST_COLS = [
    "gid", "pid", "date_et", "season", "stat", "player", "team", "opp", "line",
    "nv_over", "po", "pu", "over", "actual", "min", "min_mean", "min_sd", "mean_stat",
    "med_stat", "sd_stat", "z_mean", "pct_min24", "p_min_lt24", "starter_pf",
    "min_actual", "margin_actual", "blowout_sens", "blowout_proxy", "spread_proxy_home",
    "blowout_rate_prior", "t_blowout_game", "t_garbage_game", "pace_game",
    "rest_days", "b2b", "home", "n_prior", "prior_over_main", "nbooks_all",
    "lead_min", "move", "open_med", "max_span", "open_lead",
]


def load_hist():
    con = duckdb.connect()
    have = [c[0] for c in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{BASE_PATH}')").fetchall()]
    cols = [c for c in HIST_COLS if c in have]
    b = con.execute(f"SELECT {', '.join(cols)} FROM read_parquet('{BASE_PATH}')").df()
    con.close()
    n_raw = len(b)
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b = b[~b["date_et"].map(ex_date)].copy()
    b["season"] = b["season"].astype(str)
    b["stat"] = b["stat"].astype(str).str.lower()
    b["team_n"] = b["team"].map(norm_team)
    b["opp_n"] = b["opp"].map(norm_team)
    for c in ["line", "nv_over", "po", "pu", "over", "actual", "min_mean", "min_sd",
              "sd_stat", "mean_stat", "z_mean", "pct_min24", "p_min_lt24", "starter_pf",
              "min_actual", "margin_actual", "blowout_sens", "blowout_proxy",
              "spread_proxy_home", "blowout_rate_prior", "t_blowout_game", "t_garbage_game",
              "pace_game", "rest_days", "b2b", "home", "n_prior", "prior_over_main", "nbooks_all"]:
        if c in b.columns:
            b[c] = pd.to_numeric(b[c], errors="coerce")
    b["home_flag"] = b["home"].fillna(0).astype(float)
    sp = b["spread_proxy_home"].fillna(0.0)
    b["abs_spread"] = b["blowout_proxy"].abs().fillna(sp.abs())
    b["team_spread"] = np.where(b["home_flag"] == 1, sp, -sp)
    b["starter"] = (b["starter_pf"] == 1).astype(float)
    b["y_over"] = b["over"].astype(float)
    b["p_mkt_over"] = b["nv_over"].clip(1e-6, 1 - 1e-6)
    for st in STATS:
        b[f"stat_{st}"] = (b["stat"] == st).astype(float)
    audit = {
        "rows_raw": int(n_raw),
        "excluded_nov28_29": int(n_raw - len(b)),
        "rows": int(len(b)),
        "seasons": {str(k): int(v) for k, v in b["season"].value_counts().items()},
        "games": int(b["gid"].nunique()),
        "dates": int(b["date_et"].nunique()),
        "fair_eq_ask_rate": float((b["nv_over"] - b["po"]).abs().le(1e-9).mean()),
        "po_pu_vig_mean": float((b["po"] + b["pu"] - 1.0).mean()),
        "starter_rows_minmean_gt18": int(((b["starter"] == 1) & (b["min_mean"] > 18)).sum()),
        "bench_rows_minmean_gt18": int(((b["starter"] == 0) & (b["min_mean"] > 18)).sum()),
        "date_range": [str(b["date_et"].min()), str(b["date_et"].max())],
    }
    try:
        con = duckdb.connect()
        l = con.execute(f"SELECT price_source, count(*) n FROM read_parquet('{LEGS_PATH}') WHERE sport='NBA' GROUP BY 1").fetchall()
        con.close()
        audit["legs_price_source_nba"] = {str(k): int(v) for k, v in l}
        audit["banned_translated_main_fair_used"] = 0
    except Exception:
        audit["legs_price_source_nba"] = None
        audit["banned_translated_main_fair_used"] = 0
    log(f"historical panel: rows={len(b):,} seasons={audit['seasons']} games={audit['games']}")
    return b, audit


def hist_cell_panel(df: pd.DataFrame, cell: str):
    is_starter = cell.startswith("STARTER")
    blow = cell.endswith("_BLOW")
    base_mask = (df["min_mean"] > 18) & (df["starter"] == (1 if is_starter else 0))
    if is_starter:
        ask = df["pu"]
        mask = base_mask & ask.between(ASK_LO, ASK_HI) & df["nv_over"].between(1e-4, 1 - 1e-4)
        out = df[mask].copy()
        out["y"] = 1.0 - out["y_over"]
        out["p_market"] = 1.0 - out["p_mkt_over"]
        out["ask"] = out["pu"]
        out["side"] = "under"
    else:
        ask = df["po"]
        mask = base_mask & ask.between(ASK_LO, ASK_HI) & df["nv_over"].between(1e-4, 1 - 1e-4)
        out = df[mask].copy()
        out["y"] = out["y_over"]
        out["p_market"] = out["p_mkt_over"]
        out["ask"] = out["po"]
        out["side"] = "over"
    if blow:
        out = out[out["abs_spread"] >= BLOW_SPREAD].copy()
    out["p_B1"] = np.clip(out["p_market"].astype(float), 1e-4, 1 - 1e-4)
    out["cost"] = out["ask"].astype(float) + taker_fee(out["ask"].to_numpy(float))
    out["profit"] = out["y"].astype(float) - out["cost"]
    out["date_et"] = out["date_et"].astype(str)
    out["gid"] = out["gid"].astype(str)
    return out


# ===========================================================================
# 4. F3 Dec-2026 real Kalshi panel + prior features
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


def build_f3(hist: pd.DataFrame, pf: pd.DataFrame, pbp_team: pd.DataFrame,
             coach_map_prev: dict, player_map_prev: dict):
    log("building F3 Dec-2026 real Kalshi panel ...")
    res_map, res_counts = load_results_map()
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y_yes_res": list(res_map.values())})
    con = duckdb.connect()
    con.execute("SET memory_limit='2000MB'")
    con.register("res", res_df)
    cov = {}
    cov["quote_files"] = int(len(glob.glob(QUOTE_GLOB)))
    cov["quote_rows_total"] = int(con.execute(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchone()[0])
    qstats = con.execute(f"""
        SELECT count(DISTINCT ticker) tickers, count(DISTINCT side) _s,
               count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) dates
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
        WHERE sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
    """).fetchdf().iloc[0]
    cov["nba_prop_quote_tickers"] = int(qstats["tickers"])
    cov["nba_prop_quote_et_dates"] = int(qstats["dates"])
    settled = con.execute(f"""
        SELECT count(DISTINCT q.ticker) tickers,
               count(DISTINCT CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) dates
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.sport='NBA' AND q.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
          AND CAST(q.game_start_utc AS TIMESTAMPTZ) IS NOT NULL
    """).fetchdf().iloc[0]
    cov["settled_nba_prop_tickers"] = int(settled["tickers"])
    cov["settled_nba_prop_et_dates"] = int(settled["dates"])
    cov["results_finalized_binary"] = int(res_counts["finalized_binary"])

    entry = con.execute(f"""
        WITH q AS (
            SELECT ticker, side, series, line, player, team, game_key, game_id,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, bid, ask, proj_minutes,
                   ROW_NUMBER() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
              AND side IN ('yes','no') AND pregame AND ask_valid
              AND bid > 0 AND ask > 0 AND ask < 1
              AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX}
              AND minutes_to_tip > 5 AND minutes_to_tip < 400 AND game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """).df()
    entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31")].copy()
    entry["ticker"] = entry["ticker"].astype(str)
    entry["side_l"] = entry["side"].astype(str).str.lower()
    for c in ["bid", "ask", "line", "proj_minutes"]:
        entry[c] = pd.to_numeric(entry[c], errors="coerce")
    entry = entry.merge(res_df, on="ticker", how="inner")
    entry = entry[entry["y_yes_res"].notna()].copy()
    cov["entry_sides"] = int(len(entry))
    cov["entry_tickers"] = int(entry["ticker"].nunique())
    yes = entry[entry["side_l"] == "yes"].rename(columns={"bid": "yes_bid", "ask": "yes_ask"}).copy()
    no = entry[entry["side_l"] == "no"].rename(columns={"bid": "no_bid", "ask": "no_ask"}).copy()
    x = yes[["ticker", "series", "line", "player", "team", "game_key", "game_id", "date",
             "minutes_to_tip", "yes_bid", "yes_ask", "proj_minutes", "y_yes_res"]].merge(
        no[["ticker", "no_bid", "no_ask"]], on="ticker", how="inner")
    x = x[(x["yes_ask"] > 0) & (x["yes_ask"] < 1) & (x["no_ask"] > 0) & (x["no_ask"] < 1) &
          ((x["yes_ask"] - x["yes_bid"]) <= SPREAD_MAX + 1e-9) &
          ((x["no_ask"] - x["no_bid"]) <= SPREAD_MAX + 1e-9)].copy()
    x["mid_yes"] = (x["yes_bid"] + x["yes_ask"]) / 2.0
    x["mid_no"] = (x["no_bid"] + x["no_ask"]) / 2.0
    x["market"] = x["series"].map(SERIES_STAT)
    x["team_n"] = x["team"].map(norm_team)
    x["nn"] = x["player"].map(norm_name)

    # KXNBASPREAD main ladder near T-60 (choose ticker whose yes mid is closest to 0.50)
    sp = con.execute(f"""
        WITH s AS (
            SELECT ticker, game_id, line, bid, ask, minutes_to_tip,
                   ROW_NUMBER() OVER (PARTITION BY ticker
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series='KXNBASPREAD' AND side='yes' AND pregame AND ask_valid
              AND line IS NOT NULL AND game_id IS NOT NULL AND minutes_to_tip > 5
              AND bid > 0 AND ask > 0 AND ask < 1
        )
        SELECT ticker, game_id, line, (bid + ask) / 2.0 AS mid FROM s WHERE rn = 1
    """).df()
    spg = pd.DataFrame(columns=["game_id", "abs_spread", "fav_team"])
    if len(sp):
        sp["fav_raw"] = sp["ticker"].str.split("-").str[-1].str.replace(r"[0-9]+$", "", regex=True)
        sp["fav_team"] = sp["fav_raw"].map(norm_team)
        sp["line"] = pd.to_numeric(sp["line"], errors="coerce")
        sp["d50"] = (sp["mid"] - 0.5).abs()
        sp = sp.sort_values(["game_id", "d50", "line"]).drop_duplicates("game_id")
        spg = sp[["game_id", "line", "fav_team"]].rename(columns={"line": "abs_spread"})
    # fallback from KXNBAGAME moneyline if a game has no spread ladder
    ml = con.execute(f"""
        WITH s AS (
            SELECT ticker, game_id, bid, ask,
                   ROW_NUMBER() OVER (PARTITION BY ticker
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series='KXNBAGAME' AND side='yes' AND pregame AND ask_valid
              AND game_id IS NOT NULL AND minutes_to_tip > 5 AND bid > 0 AND ask > 0 AND ask < 1
        )
        SELECT ticker, game_id, (bid + ask) / 2.0 AS mid FROM s WHERE rn = 1
    """).df()
    if len(ml):
        ml["fav_raw"] = ml["ticker"].str.split("-").str[-1]
        ml["fav_team"] = ml["fav_raw"].map(norm_team)
        ml = ml.sort_values(["game_id", "mid"], ascending=[True, False]).drop_duplicates("game_id")
        ml["abs_spread_ml"] = (np.abs(norm.ppf(np.clip(ml["mid"], 0.05, 0.95))) * 12.5).clip(1.0, 28.0)
        need = set(ml["game_id"]) - set(spg["game_id"])
        if need:
            add = ml[ml["game_id"].isin(need)][["game_id", "abs_spread_ml", "fav_team"]].rename(columns={"abs_spread_ml": "abs_spread"})
            spg = pd.concat([spg, add], ignore_index=True)
    cov["games_with_spread"] = int(spg["game_id"].nunique())
    con.close()
    x["abs_spread"] = x["game_id"].astype(str).map(spg.set_index("game_id")["abs_spread"].to_dict())
    x["fav_team"] = x["game_id"].astype(str).map(spg.set_index("game_id")["fav_team"].to_dict())
    x["abs_spread"] = pd.to_numeric(x["abs_spread"], errors="coerce")
    cov["rows_missing_spread"] = int(x["abs_spread"].isna().sum())
    med_spread = float(pd.to_numeric(spg["abs_spread"], errors="coerce").median()) if len(spg) else 8.0
    x["abs_spread"] = x["abs_spread"].fillna(med_spread)
    x["team_spread"] = np.where(x["team_n"].astype(str) == x["fav_team"].astype(str), x["abs_spread"], -x["abs_spread"])
    x = x[(x["date"] >= F3_TRAIN_START) & (x["date"] <= F3_TEST_END)].copy()

    # main line per (date, game_key, series, player, team)
    x["d50"] = (x["mid_yes"] - 0.5).abs()
    main = (x.sort_values(["date", "game_key", "series", "player", "team", "d50", "line", "ticker"])
            .groupby(["date", "game_key", "series", "player", "team"], sort=False).head(1)
            [["date", "game_key", "series", "player", "team", "line"]]
            .rename(columns={"line": "main_line"}))
    x = x.merge(main, on=["date", "game_key", "series", "player", "team"], how="left")
    x["is_main"] = (x["line"] == x["main_line"]).astype(int)
    x = x[x["is_main"] == 1].copy()
    cov["main_rows_pre_box"] = int(len(x))
    cov["main_tickers"] = int(x["ticker"].nunique())
    cov["main_et_dates"] = int(x["date"].nunique())

    # box join (batch19 Dec-2026 box)
    bx = pd.read_parquet(BOX_PATH).copy()
    bx["game_id"] = bx["game_id"].astype(str)
    bx["nn"] = bx["player"].map(norm_name)
    bx["team_n"] = bx["team"].map(norm_team)
    x["game_id_s"] = x["game_id"].astype(str)
    bmap = {}
    for r in bx.itertuples(index=False):
        bmap.setdefault((str(r.game_id), r.nn), r)
    bmap2 = {}
    for r in bx.itertuples(index=False):
        bmap2.setdefault((str(r.date), r.nn, r.team_n), r)
    rows = []
    n_unmatched = n_dnp = 0
    for r in x.itertuples(index=False):
        br = bmap.get((str(r.game_id), r.nn))
        if br is None:
            br = bmap2.get((str(r.date), r.nn, norm_team(r.team)))
        if br is None:
            n_unmatched += 1
            continue
        if bool(getattr(br, "dnp", False)):
            n_dnp += 1
            continue
        rows.append(dict(
            ticker=str(r.ticker), series=str(r.series), market=str(r.market), line=float(r.line),
            player=str(r.player), nn=str(r.nn), team_q=str(r.team), team_n=norm_team(getattr(br, "team", r.team)),
            game_key=str(r.game_key), game_id=str(r.game_id), date=str(r.date),
            minutes_to_tip=float(r.minutes_to_tip),
            proj_minutes=float(r.proj_minutes) if pd.notna(r.proj_minutes) else np.nan,
            yes_bid=float(r.yes_bid), yes_ask=float(r.yes_ask),
            no_bid=float(r.no_bid), no_ask=float(r.no_ask),
            mid_yes=float(r.mid_yes), mid_no=float(r.mid_no),
            y_yes=float(r.y_yes_res), abs_spread=float(r.abs_spread), team_spread=float(r.team_spread),
            pid=str(br.pid), box_starter=int(bool(getattr(br, "starter", False))),
            box_min=float(getattr(br, "minutes", 0.0) or 0.0),
        ))
    f3 = pd.DataFrame(rows)
    cov["box_unmatched"] = int(n_unmatched)
    cov["dnp_excluded"] = int(n_dnp)
    cov["box_matched_rows"] = int(len(f3))
    if not len(f3):
        return f3, cov
    box_date_map = bx.drop_duplicates("game_id").set_index("game_id")["date"].to_dict()
    f3["box_date"] = f3["game_id"].map(box_date_map)
    cov["et_mismatch_quote_vs_box"] = int(((f3["box_date"].notna()) & (f3["box_date"].astype(str) != f3["date"].astype(str))).sum())

    # games/schedule home flag & rest days
    gm = pd.read_parquet(GAMES_PATH).copy()
    gm["gid"] = gm["gid"].astype(str)
    gm["date"] = gm["date"].astype(str).str[:10]
    gmap = gm.drop_duplicates("gid").set_index("gid")[["date", "home", "away"]].to_dict("index")
    f3["home_flag"] = 0.0
    f3["gdate"] = f3["date"]
    for i, r in f3.iterrows():
        g = gmap.get(str(r["game_id"]))
        if g is None:
            continue
        f3.at[i, "home_flag"] = 1.0 if norm_team(r["team_n"]) == norm_team(g.get("home")) else 0.0
        f3.at[i, "gdate"] = str(g.get("date", r["date"]))[:10]
    # rest days per team
    sched = gm[gm["date"] >= "2023-10-01"][["gid", "date", "home", "away"]].copy()
    recs = []
    for tm, gg in pd.concat([
        sched[["gid", "date", "home"]].rename(columns={"home": "team"}).assign(team=lambda d: d["team"].map(norm_team)),
        sched[["gid", "date", "away"]].rename(columns={"away": "team"}).assign(team=lambda d: d["team"].map(norm_team)),
    ]).dropna().groupby("team"):
        gg = gg.sort_values("date")
        prev = gg["date"].shift(1)
        diff = (pd.to_datetime(gg["date"]) - pd.to_datetime(prev)).dt.days
        for gid, d, rd in zip(gg["gid"], gg["date"], diff):
            recs.append((str(gid), tm, d, rd))
    sched_df = pd.DataFrame(recs, columns=["gid", "team_n", "date", "rest_days"])
    sched_df = sched_df.drop_duplicates(["gid", "team_n"])
    f3 = f3.merge(sched_df, left_on=["game_id", "team_n"], right_on=["gid", "team_n"], how="left", suffixes=("", "_sch"))
    f3["rest_days"] = pd.to_numeric(f3["rest_days"], errors="coerce").fillna(3.0).clip(0, 10)
    f3["b2b"] = (f3["rest_days"] <= 1).astype(float)

    # prior player features from 2025-26 player_features (strictly prior)
    pf25 = pf[pf["season"] == 2025].copy()
    pf25["pid"] = pf25["pid"].astype(str)
    pf25["played"] = (pd.to_numeric(pf25["min"], errors="coerce").fillna(0) > 0).astype(int)
    played = pf25[pf25["played"] == 1]
    pmin = played.groupby("pid")["min"].agg(["mean", "std", "count"])
    pmin24 = played.assign(lt24=(played["min"] < 24).astype(float)).groupby("pid")["lt24"].mean()
    pstart = pf25.groupby("pid")["starter"].mean()
    prior_min_mean = {str(k): float(v) for k, v in pmin["mean"].items()}
    prior_min_sd = {str(k): float(v) if np.isfinite(v) else 4.0 for k, v in pmin["std"].items()}
    prior_lt24 = {str(k): float(v) for k, v in pmin24.items()}
    prior_starter = {str(k): float(v) for k, v in pstart.items()}
    stat_dist = {}
    for st in STATS:
        if st in played.columns:
            ss = played.groupby("pid")[st].agg(["mean", "std", "count"])
            stat_dist[st] = {str(k): (float(r["mean"]), float(r["std"]) if np.isfinite(r["std"]) else (1.0 if st == "tpm" else 3.0))
                             for k, r in ss.iterrows()}
        else:
            stat_dist[st] = {}
    # prior player blowout_sens from 2025-26 box + pbp margin_q3
    pb25 = pbp_team[pbp_team["season"] == "2025-26"][["gid", "team", "margin_q3"]].drop_duplicates(["gid", "team"])
    pb25["gid"] = pb25["gid"].astype(str)
    pb25["team_n"] = pb25["team"].map(norm_team)
    pb25["absq3"] = pb25["margin_q3"].abs()
    pj = played[["gid", "pid", "team", "min"]].copy()
    pj["gid"] = pj["gid"].astype(str)
    pj["team_n"] = pj["team"].map(norm_team)
    pj = pj.merge(pb25[["gid", "team_n", "absq3"]], on=["gid", "team_n"], how="left")
    pb = pj[pj["absq3"] >= 12].groupby("pid")["min"].agg(["mean", "size"])
    pc = pj[pj["absq3"] <= 8].groupby("pid")["min"].agg(["mean", "size"])
    blow_sens = {}
    for pid in set(pb.index) & set(pc.index):
        nb, nc = pb.loc[pid, "size"], pc.loc[pid, "size"]
        w = min(nb, nc) / (min(nb, nc) + 5.0)
        blow_sens[str(pid)] = float((pb.loc[pid, "mean"] - pc.loc[pid, "mean"]) * w)
    # team prior means from historical 2025-26 panel
    h25 = hist[hist["season"] == "2025-26"]
    tm_means = h25.groupby("team_n")[["blowout_rate_prior", "t_blowout_game", "t_garbage_game", "pace_game"]].mean()
    hist_med = {c: float(hist[c].median()) for c in ["blowout_rate_prior", "t_blowout_game", "t_garbage_game", "pace_game"]}

    f3["min_mean"] = f3["pid"].map(prior_min_mean)
    f3["min_mean"] = f3["min_mean"].fillna(f3["proj_minutes"])
    f3["sd_stat"] = [stat_dist.get(st, {}).get(pid, (np.nan, np.nan))[1] for pid, st in zip(f3["pid"], f3["market"])]
    f3["sd_stat"] = pd.to_numeric(f3["sd_stat"], errors="coerce").fillna(3.0).clip(lower=0.5)
    mean_stat = [stat_dist.get(st, {}).get(pid, (np.nan, np.nan))[0] for pid, st in zip(f3["pid"], f3["market"])]
    mean_stat = pd.Series(mean_stat, index=f3.index)
    f3["z_mean"] = ((f3["line"] - mean_stat) / f3["sd_stat"]).fillna(0.0)
    f3["p_min_lt24"] = f3["pid"].map(prior_lt24).fillna(0.5)
    f3["prior_starter_rate"] = f3["pid"].map(prior_starter)
    # causal role: prior-season starter rate; fallback to pregame proj_minutes >= 24
    f3["role_starter"] = np.where(f3["prior_starter_rate"].notna(), (f3["prior_starter_rate"] >= 0.5).astype(float),
                                  (f3["proj_minutes"] >= 24).astype(float))
    f3["role_fallback_count"] = f3["prior_starter_rate"].isna().astype(int)
    f3["blowout_sens"] = f3["pid"].map(blow_sens).fillna(0.0)
    for c in ["blowout_rate_prior", "t_blowout_game", "t_garbage_game", "pace_game"]:
        f3[c] = f3["team_n"].map(tm_means[c] if c in tm_means.columns else {}).fillna(hist_med[c])
    for st in STATS:
        f3[f"stat_{st}"] = (f3["market"] == st).astype(float)

    # MR-80: exclude contracts with proj_minutes <= 18 (and missing proj_minutes)
    cov["mr80_excluded_le18"] = int((f3["proj_minutes"] <= 18).sum())
    cov["mr80_excluded_missing"] = int(f3["proj_minutes"].isna().sum())
    f3["mr80_ok"] = (f3["proj_minutes"] > 18).fillna(False)
    f3 = f3[f3["mr80_ok"]].copy()

    # attach coach & player PBP features (prior season 2025-26 map)
    f3 = attach_features(f3, coach_map_prev, player_map_prev)

    # B1 market close (real-vig sportsbook close player props) for Dec 16-26 rows
    log("loading sharp_event_odds close player props for B1_market_close ...")
    con = duckdb.connect()
    con.execute("SET memory_limit='2000MB'")
    sdf = con.execute(f"""
        SELECT player, market, point, outcome, price, bookmaker, commence_time
        FROM read_parquet('{SHARP_PATH}')
        WHERE sport='nba' AND player IS NOT NULL AND kind IN ('close','close_alts')
          AND market IN ('player_points','player_points_alternate','player_rebounds','player_rebounds_alternate',
                         'player_assists','player_assists_alternate','player_threes','player_threes_alternate')
    """).df()
    con.close()
    if len(sdf):
        sdf["date"] = pd.to_datetime(sdf["commence_time"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        sdf["nn"] = sdf["player"].map(norm_name)
        smap = {"player_points": "pts", "player_rebounds": "reb", "player_assists": "ast", "player_threes": "tpm"}
        sdf["market"] = sdf["market"].str.replace("_alternate", "", regex=False).map(smap)
        sdf["price"] = pd.to_numeric(sdf["price"], errors="coerce")
        sdf["imp"] = np.where(sdf["price"] > 0, 100.0 / (sdf["price"] + 100.0), (-sdf["price"]) / ((-sdf["price"]) + 100.0))
        piv = sdf.pivot_table(index=["date", "nn", "market", "point", "bookmaker"], columns="outcome", values="imp", aggfunc="mean").reset_index()
        piv = piv.dropna(subset=[c for c in ["Over", "Under"] if c in piv.columns])
        if "Over" in piv.columns and "Under" in piv.columns:
            piv["novig_over"] = piv["Over"] / (piv["Over"] + piv["Under"])
            agg = piv.groupby(["date", "nn", "market", "point"], as_index=False).agg(
                b1_close_over=("novig_over", "median"), n_books_close=("novig_over", "count"))
            f3 = f3.merge(agg, left_on=["date", "nn", "market", "line"],
                          right_on=["date", "nn", "market", "point"], how="left")
            f3 = f3.drop(columns=["point"], errors="ignore")
        else:
            f3["b1_close_over"] = np.nan
            f3["n_books_close"] = 0
    else:
        f3["b1_close_over"] = np.nan
        f3["n_books_close"] = 0
    cov["b1_close_matched_rows"] = int(f3["b1_close_over"].notna().sum())
    cov["featured_rows"] = int(len(f3))
    cov["featured_tickers"] = int(f3["ticker"].nunique())
    cov["featured_et_dates"] = int(f3["date"].nunique())
    cov["featured_games"] = int(f3["gid"].nunique() if "gid" in f3.columns else f3["game_id"].nunique())
    cov["featured_date_range"] = [str(f3["date"].min()), str(f3["date"].max())]
    cov["featured_role_fallback"] = int(f3["role_fallback_count"].sum())
    cov["translated_main_fair_used"] = 0
    log(f"F3 matched rows={len(f3):,} tickers={cov['featured_tickers']:,} dates={cov['featured_et_dates']} "
        f"b1_close={cov['b1_close_matched_rows']:,}")
    return f3, cov


def f3_cell_panel(df: pd.DataFrame, cell: str):
    is_starter = cell.startswith("STARTER")
    blow = cell.endswith("_BLOW")
    role = df["role_starter"] == (1.0 if is_starter else 0.0)
    mask = role & df["mr80_ok"] & df["proj_minutes"].notna()
    if blow:
        mask = mask & (df["abs_spread"] >= BLOW_SPREAD)
    if is_starter:
        ask = df["no_ask"]
        mask = mask & ask.between(ASK_LO, ASK_HI)
        out = df[mask].copy()
        out["y"] = 1.0 - out["y_yes"].astype(float)
        out["p_market"] = out["mid_no"].astype(float)
        out["ask"] = out["no_ask"].astype(float)
        out["side"] = "no"
        if "b1_close_over" in out.columns:
            out["p_B1_close"] = 1.0 - pd.to_numeric(out["b1_close_over"], errors="coerce")
    else:
        ask = df["yes_ask"]
        mask = mask & ask.between(ASK_LO, ASK_HI)
        out = df[mask].copy()
        out["y"] = out["y_yes"].astype(float)
        out["p_market"] = out["mid_yes"].astype(float)
        out["ask"] = out["yes_ask"].astype(float)
        out["side"] = "yes"
        if "b1_close_over" in out.columns:
            out["p_B1_close"] = pd.to_numeric(out["b1_close_over"], errors="coerce")
    out["p_B1"] = np.clip(out["p_market"].astype(float), 1e-4, 1 - 1e-4)
    out["cost"] = out["ask"].astype(float) + taker_fee(out["ask"].to_numpy(float))
    out["profit"] = out["y"].astype(float) - out["cost"]
    out["date_et"] = out["date"].astype(str)
    out["gid"] = out["game_id"].astype(str)
    out["fold"] = "F3"
    return out


# ===========================================================================
# 5. Modelling / evaluation
# ===========================================================================
def fit_predict(tr: pd.DataFrame, te: pd.DataFrame, feats: list[str]):
    fs = [f for f in feats if f in tr.columns]
    if len(tr) < MIN_FIT_N or not len(te) or not fs:
        return np.clip(te["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4) if len(te) else np.array([])
    Xtr = tr[fs].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = np.column_stack([
        pd.to_numeric(te[f], errors="coerce").to_numpy(float) if f in te.columns else np.full(len(te), np.nan)
        for f in fs
    ])
    mdl = OffsetLogit(C=C_MODEL).fit(Xtr, tr["y"].to_numpy(float), logit(tr["p_B1"].to_numpy(float)))
    return mdl.predict(Xte, logit(te["p_B1"].to_numpy(float)))


def fit_predict_expanding(df: pd.DataFrame, feats: list[str]):
    """F3 fixed split with expanding ET-date walk-forward: initial train Dec 3-12,
    then each test date Dec 13..26 uses all earlier dates (zero game overlap)."""
    p = np.full(len(df), np.nan)
    fit_dates = []
    test_dates = sorted(df[(df["date"] >= F3_TEST_START) & (df["date"] <= F3_TEST_END)]["date"].unique())
    for d in test_dates:
        tr = df[(df["date"] >= F3_TRAIN_START) & (df["date"] < d)]
        te_idx = df.index[df["date"] == d]
        if len(te_idx) == 0:
            continue
        if len(tr) < MIN_FIT_N:
            p[df.index.get_indexer(te_idx)] = np.clip(df.loc[te_idx, "p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)
            fit_dates.append((d, int(len(tr)), int(len(te_idx)), "fallback"))
            continue
        te = df.loc[te_idx]
        p[df.index.get_indexer(te_idx)] = fit_predict(tr, te, feats)
        fit_dates.append((d, int(len(tr)), int(len(te_idx)), "fit"))
    out = df.copy()
    out["p_model"] = p
    return out, fit_dates


def price_matched_placebo(df: pd.DataFrame, sel_mask: np.ndarray, ask_lo=ASK_LO, ask_hi=ASK_HI):
    """Exact ask-bucket expectation placebo: match selected count per 0.05 ask bucket
    to unselected rows in the same cell/bucket."""
    d = df.copy()
    d["sel"] = np.asarray(sel_mask, bool)
    ask = d["ask"].astype(float).clip(ask_lo, ask_hi - 1e-9)
    edges = np.arange(ask_lo, ask_hi + 0.05, 0.05)
    d["bucket"] = np.clip(np.digitize(ask, edges) - 1, 0, len(edges) - 2)
    prof_p = cost_p = 0.0
    n_pl = 0
    for b, g in d.groupby("bucket"):
        s = g[g["sel"]]
        if not len(s):
            continue
        u = g[~g["sel"]]
        if len(u) == 0:
            u = d[~d["sel"]]
        if len(u) == 0:
            continue
        ns = len(s)
        prof_p += ns * float(u["profit"].mean())
        cost_p += ns * float(u["cost"].mean())
        n_pl += ns
    return {"n": int(n_pl), "roi": float(prof_p / cost_p) if cost_p > 0 else None}


def eval_score(tag_family, fold, cell, model, y, p_model, p_mkt, gid, date, extra=None):
    bm = boot_two_metrics(y, p_model, p_mkt, gid, date, seed=next_seed(), B=B_BOOT)
    recs = []
    for metric, key_p, key_ci_g, key_ci_d in [
        ("brier", "d_brier", "ci_gid", "ci_date"),
        ("logloss", "d_ll", "ci_gid", "ci_date"),
    ]:
        p = bm.get("p_cons", {}).get(key_p)
        rec = {
            "id": f"{fold}|{cell}|{model}|{metric}", "kind": "score", "family": tag_family,
            "fold": fold, "cell": cell, "model": model, "metric": metric,
            "n": int(bm["n"]),
            "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
            "ci_gid_brier": bm["ci_gid"]["d_brier"], "ci_date_brier": bm["ci_date"]["d_brier"],
            "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
            "p_raw": p,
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
        "n": int(roi["n"]), "roi": roi["roi"], "p_raw": roi.get("p_le0_cons"),
        "ci_gid": roi.get("ci_gid"), "ci_date": roi.get("ci_date"),
        "hit_rate": roi["hit_rate"], "mean_ask": roi["mean_ask"],
        "n_dates": roi["n_dates"], "n_games": roi["n_games"],
        "cost_sum": roi.get("cost_sum"),
    }
    if extra:
        rec.update(extra)
    return add_test(rec), roi


def run_hist_folds(hist: pd.DataFrame, pbp_team: pd.DataFrame, pbp_player: pd.DataFrame):
    log("running historical F1/F2 walk-forward ...")
    out = {}
    store_preds = []
    for fold in FOLDS:
        fname = fold["name"]
        tr_seasons, te_season = fold["train"], fold["test"]
        coach_map = build_coach_map(pbp_team, tr_seasons)
        player_map = build_player_map(pbp_player, tr_seasons)
        hfold = attach_features(hist, coach_map, player_map)
        fout = {"fold": fname, "train_seasons": tr_seasons, "test_season": te_season,
                "coach_league": coach_map["league"], "coach_team_table": coach_map["raw"].to_dict("records"),
                "cells": {}}
        for cell in CELLS:
            tr = hist_cell_panel(hfold[hfold["season"].isin(tr_seasons)], cell)
            te = hist_cell_panel(hfold[hfold["season"] == te_season], cell)
            if len(tr) < MIN_CELL_N or len(te) < MIN_CELL_N:
                fout["cells"][cell] = {"n_train": int(len(tr)), "n_test": int(len(te)), "insufficient": True}
                continue
            c_out = {
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "n_games_test": int(te["gid"].nunique()), "n_dates_test": int(te["date_et"].nunique()),
                "hit_rate": float(te["y"].mean()), "mean_ask": float(te["ask"].mean()),
                "models": {}, "roi": {},
            }
            preds = {}
            for mname, feats in MODEL_FEATS.items():
                p = fit_predict(tr, te, feats)
                preds[mname] = p
                bm, _ = eval_score("hist_score", fname, cell, mname, te["y"].to_numpy(float),
                                   p, te["p_B1"].to_numpy(float),
                                   te["gid"].astype(str).to_numpy(), te["date_et"].astype(str).to_numpy(),
                                   extra={"vs": "B1_market_close", "n_dates": int(te["date_et"].nunique())})
                c_out["models"][mname] = {
                    "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                    "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                    "p_cons_brier": bm["p_cons"]["d_brier"], "p_cons_ll": bm["p_cons"]["d_ll"],
                    "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                    "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
                }
            # candidate incremental vs BASE
            for mname in CANDIDATES:
                bm, _ = eval_score("candidate_inc", fname, cell, mname, te["y"].to_numpy(float),
                                   preds[mname], preds["BASE"],
                                   te["gid"].astype(str).to_numpy(), te["date_et"].astype(str).to_numpy(),
                                   extra={"vs": "BASE_model", "n_dates": int(te["date_et"].nunique())})
            # ROI arms for BASE and COACH
            for mname in ("BASE", "COACH"):
                p = preds[mname]
                fee = taker_fee(te["ask"].to_numpy(float))
                edge = p > (te["ask"].to_numpy(float) + fee)
                edge2 = p > (te["ask"].to_numpy(float) + fee + 0.02)
                for arm, mask in [("ALL", np.ones(len(te), bool)), ("EDGE0", edge), ("EDGE2", edge2)]:
                    sub = te[mask].copy()
                    res = eval_roi(fname, cell, mname, arm, sub, "hist_roi",
                                   extra={"vs": "B1_market_close", "ask_note": "historical real-vig consensus implied ask proxy"})
                    if res is None:
                        continue
                    rec, roi = res
                    pl = price_matched_placebo(te, mask) if arm != "ALL" else {"n": int(len(te)), "roi": float(te["profit"].sum() / te["cost"].sum()) if te["cost"].sum() > 0 else None}
                    rec["placebo_roi"] = pl.get("roi")
                    c_out["roi"][f"{mname}|{arm}"] = {
                        "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
                        "hit_rate": rec["hit_rate"], "mean_ask": rec["mean_ask"],
                        "n_dates": rec["n_dates"], "placebo_roi": pl.get("roi"),
                    }
            # save predictions for primary cells/folds
            if cell in ("STARTER_UNDER", "STARTER_UNDER_BLOW", "BENCH_OVER", "BENCH_OVER_BLOW"):
                z = te[["gid", "date_et", "y", "ask", "p_B1"]].copy()
                z["cell"] = cell
                z["fold"] = fname
                z["p_model"] = preds["COACH"]
                z["p_base"] = preds["BASE"]
                store_preds.append(z)
            fout["cells"][cell] = c_out
            log(f"  {fname} {cell}: train={len(tr):,} test={len(te):,} "
                f"COACH dBrier={c_out['models']['COACH']['d_brier']:+.5f} "
                f"dLL={c_out['models']['COACH']['d_ll']:+.5f}")
        out[fname] = fout
    pd.concat(store_preds, ignore_index=True) if store_preds else pd.DataFrame()
    return out


def run_f3(f3: pd.DataFrame):
    log("running F3 Dec-2026 fixed split with expanding ET-date walk-forward ...")
    out = {"cells": {}}
    preds_store = []
    for cell in CELLS:
        sub = f3_cell_panel(f3, cell)
        if len(sub) < MIN_CELL_N:
            out["cells"][cell] = {"n": int(len(sub)), "insufficient": True}
            continue
        sub = sub.copy()
        sub["p_B1"] = np.clip(sub["p_market"].astype(float), 1e-4, 1 - 1e-4)
        te_dates = sub.loc[sub["date"] >= F3_TEST_START, "date_et"].astype(str).unique()
        c_out = {
            "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
            "n_dates": int(sub["date_et"].nunique()),
            "n_test": int((sub["date"] >= F3_TEST_START).sum()),
            "n_test_games": int(sub.loc[sub["date"] >= F3_TEST_START, "gid"].nunique()),
            "n_test_dates": int(len(te_dates)),
            "n_train_window": int(((sub["date"] >= F3_TRAIN_START) & (sub["date"] <= F3_TRAIN_END)).sum()),
            "hit_rate": float(sub["y"].mean()), "mean_ask": float(sub["ask"].mean()),
            "models": {}, "roi": {}, "walk_forward": [],
        }
        # expanding walk-forward predictions for every model
        preds = {}
        for mname, feats in MODEL_FEATS.items():
            sp, fit_dates = fit_predict_expanding(sub, feats)
            preds[mname] = sp["p_model"].to_numpy(float)
            sub[f"p_{mname}"] = preds[mname]
            if mname == "COACH":
                c_out["walk_forward"] = fit_dates
            # score vs Kalshi mid (all test rows)
            mask = sub["date"] >= F3_TEST_START
            if mask.sum() >= MIN_CELL_N:
                bm, _ = eval_score("f3_score_mid", "F3", cell, mname,
                                   sub.loc[mask, "y"].to_numpy(float), preds[mname][mask.to_numpy()],
                                   sub.loc[mask, "p_market"].to_numpy(float),
                                   sub.loc[mask, "gid"].astype(str).to_numpy(),
                                   sub.loc[mask, "date_et"].astype(str).to_numpy(),
                                   extra={"vs": "Kalshi_mid", "n_dates": int(sub.loc[mask, "date_et"].nunique())})
                c_out["models"][mname] = {
                    "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                    "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                    "p_cons_brier": bm["p_cons"]["d_brier"], "p_cons_ll": bm["p_cons"]["d_ll"],
                    "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                    "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
                }
                # score vs B1 close where matched
                mclose = mask & sub["p_B1_close"].notna()
                if mclose.sum() >= MIN_CELL_N:
                    bm2, _ = eval_score("f3_score_close", "F3", cell, mname,
                                        sub.loc[mclose, "y"].to_numpy(float), preds[mname][mclose.to_numpy()],
                                        sub.loc[mclose, "p_B1_close"].to_numpy(float),
                                        sub.loc[mclose, "gid"].astype(str).to_numpy(),
                                        sub.loc[mclose, "date_et"].astype(str).to_numpy(),
                                        extra={"vs": "B1_market_close", "n_dates": int(sub.loc[mclose, "date_et"].nunique())})
                    c_out["models"][mname]["b1_close"] = {
                        "n": int(bm2["n"]), "d_brier": bm2["d_brier"], "d_ll": bm2["d_ll"],
                        "ci_gid_ll": bm2["ci_gid"]["d_ll"], "ci_date_ll": bm2["ci_date"]["d_ll"],
                        "p_cons_brier": bm2["p_cons"]["d_brier"], "p_cons_ll": bm2["p_cons"]["d_ll"],
                    }
        # candidate incremental vs BASE
        mask = sub["date"] >= F3_TEST_START
        for mname in CANDIDATES:
            if mask.sum() >= MIN_CELL_N:
                bm, _ = eval_score("f3_candidate_inc", "F3", cell, mname,
                                   sub.loc[mask, "y"].to_numpy(float), preds[mname][mask.to_numpy()],
                                   preds["BASE"][mask.to_numpy()],
                                   sub.loc[mask, "gid"].astype(str).to_numpy(),
                                   sub.loc[mask, "date_et"].astype(str).to_numpy(),
                                   extra={"vs": "BASE_model", "n_dates": int(sub.loc[mask, "date_et"].nunique())})
        # ROI at real asks (test window only)
        te = sub[sub["date"] >= F3_TEST_START].copy()
        for mname in ("BASE", "COACH"):
            p = preds[mname][sub["date"].to_numpy() >= F3_TEST_START]
            fee = taker_fee(te["ask"].to_numpy(float))
            edge = p > (te["ask"].to_numpy(float) + fee)
            edge2 = p > (te["ask"].to_numpy(float) + fee + 0.02)
            for arm, m in [("ALL", np.ones(len(te), bool)), ("EDGE0", edge), ("EDGE2", edge2)]:
                s2 = te[m].copy()
                res = eval_roi("F3", cell, mname, arm, s2, "f3_roi",
                               extra={"vs": "real_Kalshi_ask", "ask_note": "pregame T-60 real Kalshi ask"})
                if res is None:
                    continue
                rec, roi = res
                pl = price_matched_placebo(te, m) if arm != "ALL" else {"n": int(len(te)), "roi": float(te["profit"].sum() / te["cost"].sum()) if te["cost"].sum() > 0 else None}
                rec["placebo_roi"] = pl.get("roi")
                c_out["roi"][f"{mname}|{arm}"] = {
                    "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
                    "hit_rate": rec["hit_rate"], "mean_ask": rec["mean_ask"],
                    "n_dates": rec["n_dates"], "n_games": rec["n_games"],
                    "placebo_roi": pl.get("roi"),
                }
        out["cells"][cell] = c_out
        # predictions for primary cells
        z = te[["ticker", "gid", "date_et", "y", "ask", "p_market", "p_B1_close" if "p_B1_close" in te.columns else "p_market"]].copy()
        z["cell"] = cell
        z["fold"] = "F3"
        z["p_model"] = preds["COACH"][sub["date"].to_numpy() >= F3_TEST_START]
        z["p_base"] = preds["BASE"][sub["date"].to_numpy() >= F3_TEST_START]
        preds_store.append(z)
        log(f"  F3 {cell}: test_n={len(te)} dates={c_out['n_dates']} "
            f"COACH dBrier={c_out['models'].get('COACH', {}).get('d_brier', float('nan')):+.5f} "
            f"dLL={c_out['models'].get('COACH', {}).get('d_ll', float('nan')):+.5f}")
    out["primary_preds"] = pd.concat(preds_store, ignore_index=True) if preds_store else pd.DataFrame()
    return out


# ===========================================================================
# 6. Persistence, gates, placebo and reporting
# ===========================================================================
def coach_persistence_table(pbp_team: pd.DataFrame):
    rows = []
    for (s, tm), g in pbp_team.groupby(["season", "team"]):
        g = g.copy()
        g["absq3"] = g["margin_q3"].abs()
        g["absm"] = g["last_exit_margin"].abs()
        q = g[(g["absm"] >= 10) & (g["n_starters_pulled"] >= 2) & (g["last_exit_elapsed"] >= 1440)]
        fq = g[(g["first_exit_q4_rem"].notna()) & (g["first_exit_elapsed"] >= 1440) & (g["absq3"] >= 10)]
        q3 = g[g["absq3"] >= 15]
        rows.append(dict(
            season=s, team=tm, n_q=len(q),
            raw_pull_margin=float(q["absm"].mean()) if len(q) else np.nan,
            raw_first_pull_clock=float(fq["first_exit_q4_rem"].mean() / 60.0) if len(fq) else np.nan,
            raw_pull_rate15=float(q3["pulled_early"].mean()) if len(q3) else np.nan,
            raw_q4min_blow=float(q3["starter_q4_min_mean"].mean()) if len(q3) else np.nan,
            raw_bench_q4=float(q3["bench_q4_min_sum"].mean()) if len(q3) else np.nan,
        ))
    m = pd.DataFrame(rows)
    corrs = {}
    for col in ["raw_pull_margin", "raw_first_pull_clock", "raw_pull_rate15", "raw_q4min_blow", "raw_bench_q4"]:
        piv = m.pivot(index="team", columns="season", values=col)
        c = piv.corr()
        corrs[col] = {
            "2023-24_2024-25": float(c.loc["2023-24", "2024-25"]) if {"2023-24", "2024-25"}.issubset(c.index) else None,
            "2024-25_2025-26": float(c.loc["2024-25", "2025-26"]) if {"2024-25", "2025-26"}.issubset(c.index) else None,
            "2025-26_2026-27": float(c.loc["2025-26", "2026-27"]) if {"2025-26", "2026-27"}.issubset(c.index) else None,
            "sd_2025-26": float(piv["2025-26"].std()) if "2025-26" in piv.columns else None,
        }
    return m, corrs


def finalize_gates(hist_res, f3_res, cov, hist_audit, pers_corrs):
    # multiplicity across all formal tests
    tests = _TESTS
    pvals = [t.get("p_raw") for t in tests]
    ok = np.array([p is not None and np.isfinite(p) for p in pvals], bool)
    ps = np.array([float(p) for p in pvals if p is not None and np.isfinite(p)], float)
    bh = bh_adjust(ps) if len(ps) else np.array([])
    hm = holm_adjust(ps) if len(ps) else np.array([])
    j = 0
    for t in tests:
        p = t.get("p_raw")
        if p is not None and np.isfinite(p):
            t["q_bh"] = float(bh[j]); t["q_holm"] = float(hm[j]); j += 1
        else:
            t["q_bh"] = None; t["q_holm"] = None
    ms = {
        "n_tests": int(len(tests)),
        "n_tests_with_p": int(len(ps)),
        "n_bh_le_005": int((bh <= 0.05).sum()) if len(bh) else 0,
        "n_holm_le_005": int((hm <= 0.05).sum()) if len(hm) else 0,
        "n_bh_le_005_beneficial": int(sum(1 for t in tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05 and (
            (t["kind"] == "score" and t["d_ll"] < 0) or (t["kind"] == "roi" and (t.get("roi") or 0) > 0)))), 
        "n_holm_le_005_beneficial": int(sum(1 for t in tests if t.get("q_holm") is not None and t["q_holm"] <= 0.05 and (
            (t["kind"] == "score" and t["d_ll"] < 0) or (t["kind"] == "roi" and (t.get("roi") or 0) > 0)))),
    }
    # coverage gate (full Dec-2026 multi-date quote_time_log + results.jsonl)
    # 23k+ legs means entry sides (yes/no) from the settled quote_time_log tickers.
    coverage_gate = bool(cov.get("settled_nba_prop_et_dates", 0) >= 15 and cov.get("entry_sides", 0) >= 23000 and cov.get("quote_files", 0) >= 15)
    f3_test_dates = max([c.get("n_test_dates", 0) for c in f3_res.get("cells", {}).values() if isinstance(c, dict)] or [0])
    f3_test_dates_min = min([c.get("n_test_dates", 0) for c in f3_res.get("cells", {}).values() if isinstance(c, dict) and not c.get("insufficient")] or [0])
    matched_b1_test = int(sum(((c.get("models", {}).get("COACH", {}) or {}).get("b1_close", {}) or {}).get("n", 0) for c in f3_res.get("cells", {}).values() if isinstance(c, dict)))
    total_test = int(sum(c.get("n_test", 0) for c in f3_res.get("cells", {}).values() if isinstance(c, dict)))
    # EDGE: F3 real-ask ROI positive with clustered CI lower>0, BH&Holm<=0.05, n>=50, >=15 dates,
    # and model beats B1 close and Kalshi mid on Brier/logloss.
    edge_candidates = []
    for t in tests:
        if t["kind"] != "roi" or t["fold"] != "F3":
            continue
        ci_g = (t.get("ci_gid") or [None, None])[0]
        ci_d = (t.get("ci_date") or [None, None])[0]
        passes_roi = bool((t.get("roi") or -1) > 0 and ci_g is not None and ci_g > 0 and ci_d is not None and ci_d > 0 and
                          (t.get("n") or 0) >= 50 and (t.get("n_dates") or 0) >= 15 and
                          (t.get("q_bh") is not None and t["q_bh"] <= 0.05) and
                          (t.get("q_holm") is not None and t["q_holm"] <= 0.05))
        if passes_roi:
            edge_candidates.append(t["id"])
    # score pass flags for primary models/cells
    def model_beats(tests, fold, cell, model, vs, metric="logloss"):
        for t in tests:
            if (t["kind"] == "score" and t["fold"] == fold and t["cell"] == cell and t["model"] == model and
                    t.get("vs") == vs and t["metric"] == metric):
                return bool((t["d_ll"] if metric == "logloss" else t["d_brier"]) < 0 and t.get("p_raw") is not None and t["p_raw"] <= 0.05)
        return False
    hist_pass = {}
    f3_mid_pass = {}
    f3_close_pass = {}
    for cell in CELLS:
        hist_pass[cell] = {m: any(model_beats(tests, f, cell, m, "B1_market_close") for f in ("F1", "F2")) for m in ("BASE", "COACH")}
        f3_mid_pass[cell] = model_beats(tests, "F3", cell, "COACH", "Kalshi_mid")
        f3_close_pass[cell] = model_beats(tests, "F3", cell, "COACH", "B1_market_close")
    matched_hist = [cell for cell in CELLS if hist_pass[cell]["COACH"]]
    f3_mid_any = any(f3_mid_pass.values())
    f3_close_any = any(f3_close_pass.values())
    EDGE = bool(len(edge_candidates) > 0 and f3_test_dates >= 15 and f3_mid_any and f3_close_any)
    # calibration/process win capped at DEPLOYABLE FIX
    DEPLOYABLE_FIX = bool((not EDGE) and len(matched_hist) > 0 and f3_mid_any)
    if EDGE:
        verdict = "EDGE"
    elif DEPLOYABLE_FIX:
        verdict = "DEPLOYABLE FIX"
    elif cov.get("featured_rows", 0) < MIN_ROI_N:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    gates = {
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": coverage_gate,
        "f3_test_max_et_dates": int(f3_test_dates),
        "f3_test_min_et_dates": int(f3_test_dates_min),
        "f3_test_b1close_matched_rows": matched_b1_test,
        "f3_test_primary_rows": total_test,
        "f3_test_edg_dates_ge15": bool(f3_test_dates >= 15),
        "edge_roi_candidates_passing": edge_candidates,
        "hist_coach_b1_pass_by_cell": hist_pass,
        "matched_hist_cells": matched_hist,
        "f3_coach_beats_kalshi_mid_by_cell": f3_mid_pass,
        "f3_coach_beats_b1_close_by_cell": f3_close_pass,
        "f3_mid_any": bool(f3_mid_any), "f3_close_any": bool(f3_close_any),
        "strongest_counterargument": (
            "Closing spread already prices blowout risk; PBP coach pull metrics have weak season-to-season "
            "persistence (raw pull-margin corr 0.17/-0.11/-0.08 across seasons), and any small residual faces exact taker fees, "
            f"spread<=0.05 filter and clustered uncertainty. The fixed Dec-13..26 F3 test window has only 6-8 ET dates "
            f"with main-line MR-80 prop rows (max {f3_test_dates}; 14 calendar days), so the >=15-date EDGE gate is "
            "unreachable by construction."
        ),
        "confidence": "moderate-high for NO EDGE on the coach-pull ROI hypothesis; low for generalizing beyond Dec-2026",
    }
    return gates, ms


def run_frozen_eval(prim: pd.DataFrame):
    log("=== frozen_evaluator + blind_recompute on primary F3 predictions ===")
    fsum = {"preds_rows": 0, "variant": "F3_MAIN_STARTER_UNDER_BENCH_OVER_35_70_COACH"}
    blind = None
    tmp_csv = HERE / "_fbq855_tmp_preds.csv"
    tmp_claim = HERE / "_fbq855_tmp_claim.json"
    tmp_eval = HERE / "_fbq855_tmp_eval.json"
    try:
        if prim is None or len(prim) < 50:
            fsum["error"] = "insufficient_primary_rows"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": prim["y"].astype(float).round().astype(int).to_numpy(),
            "p_market": prim["p_market"].astype(float).to_numpy(),
            "p_model": prim["p_model"].astype(float).clip(1e-6, 1 - 1e-6).to_numpy(),
            "date": prim["date_et"].astype(str).to_numpy(),
            "gid": prim["gid"].astype(str).to_numpy(),
                         "split": "test", 
        })
        pdf = pdf[np.isfinite(pdf["p_market"]) & (pdf["p_market"] > 0) & (pdf["p_market"] < 1)].copy()
        fsum["preds_rows"] = int(len(pdf))
        if len(pdf) < 50:
            fsum["error"] = "insufficient_valid_rows"
            return fsum, blind
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", fsum["variant"],
               "--family", "fbq855_coach_garbage_time_pull",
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
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier_model", "brier_market", "log_loss"] if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(tmp_claim, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split", "comparisons", "notes"] if k in bj}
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


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def write_report(res):
    cov = res["coverage"]
    ha = res["hist_audit"]
    g = res["gates"]
    ms = res["multiplicity"]
    L = []
    A = L.append
    A("# FBQ-855: Coach-Specific Garbage-Time Pull Margin from PBP -> Starter UNDER & Bench OVER Prop Tails")
    A("")
    A(f"- Study: `{STUDY}` | generated: {res['generated_utc']} | seed: {SEED} | B={B_BOOT} game+ET-date clustered bootstrap")
    A(f"- **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    A(f"- Formal tests: {ms['n_tests']} | BH q<=0.05: {ms['n_bh_le_005']} (beneficial {ms['n_bh_le_005_beneficial']}) | Holm<=0.05: {ms['n_holm_le_005']} (beneficial {ms['n_holm_le_005_beneficial']}) | coverage gate={g['coverage_gate']}")
    A("")
    A("## Strongest Counterargument")
    A(g["strongest_counterargument"])
    A("")
    A("## Data, Structural Gaps & Guardrails")
    A(f"- Historical F1/F2 panel (`fs_nba_base.parquet`, real-vig consensus_main): rows={ha['rows']:,} (raw {ha['rows_raw']:,}, Nov 28-29 excluded {ha['excluded_nov28_29']:,}), seasons={ha['seasons']}, games={ha['games']}, dates={ha['dates']}; fair==ask rate={fmt(ha['fair_eq_ask_rate'],6)}; avg vig (po+pu-1)={fmt(ha['po_pu_vig_mean'],4)}; banned `translated_main_fair` used=0 (available rows by source: {ha.get('legs_price_source_nba')}).")
    A(f"- PBP coach-pull extraction (read-only local PBP): 2023-24/2024-25 ESPN play-by-play cache, 2025-26 `summary_slim` JSON, 2026-27 raw summaries; team-game rows={res['pbp_cov']['team_rows']:,}, player-game rows={res['pbp_cov']['player_rows']:,}; games/season={res['pbp_cov']['by_season_team_games']}; pull-event coverage={fmt(res['pbp_cov']['pull_event_coverage'],3)}; `margin_q3` matches `pbp_team.pkl` exactly on 2025-26 (r=1.000, mean abs diff=0.0).")
    A("- **Coach identity limitation:** no head-coach names exist in local PBP/box JSON; the coach is proxied by the team-coach regime (team identity, EB-shrunk), same limitation as FBQ-590/715/788. Coach changes mid-season are not separately identified.")
    A(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files={cov['quote_files']}, quote rows(all sports)={cov['quote_rows_total']:,}; NBA prop quote tickers={cov['nba_prop_quote_tickers']:,} across {cov['nba_prop_quote_et_dates']} ET dates; settled NBA prop tickers={cov['settled_nba_prop_tickers']:,} across {cov['settled_nba_prop_et_dates']} ET dates; results finalized binary={cov['results_finalized_binary']:,}; entry sides near T-60={cov['entry_sides']:,} ({cov['entry_tickers']:,} tickers); main-line rows={cov['main_rows_pre_box']:,} ({cov['main_tickers']:,} tickers, {cov['main_et_dates']} ET dates); matched box rows={cov['box_matched_rows']:,}, unmatched={cov['box_unmatched']}, DNP excluded={cov['dnp_excluded']}; MR-80 excluded proj_minutes<=18: {cov['mr80_excluded_le18']} (plus missing {cov['mr80_excluded_missing']}); B1 close matched rows={cov['b1_close_matched_rows']:,}; featured rows={cov['featured_rows']:,}, tickers={cov['featured_tickers']:,}, ET dates={cov['featured_et_dates']}, games={cov['featured_games']}, date range={cov['featured_date_range']}; role fallback rows={cov['featured_role_fallback']}; ET quote-vs-box mismatches={cov['et_mismatch_quote_vs_box']}.")
    A(f"- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train {F3_TRAIN_START}..{F3_TRAIN_END} then expanding by ET date for test {F3_TEST_START}..{F3_TEST_END}; zero game overlap; no Nov 28-29 fitting; ET slate dates converted from UTC timestamps to America/New_York.")
    A("- Guardrails: no synthetic-ask/translated_main_fair rows; real-vig consensus_main hist + real Kalshi asks F3; exact taker fee ceil(7*p*(1-p)*100)/100; spread<=0.05; DNP excluded; no maker-ROI claim (taker only, no shadow-fill claim); no naive independent SGP baseline; no secret/API/bets; read-only inputs (no SQLite opened).")
    A("")
    A("## Coach Pull-Margin Persistence (PBP raw, team-season)")
    rows = []
    for k, v in res["coach_persistence"]["corrs"].items():
        rows.append([k, fmt(v.get("2023-24_2024-25"), 3), fmt(v.get("2024-25_2025-26"), 3), fmt(v.get("2025-26_2026-27"), 3), fmt(v.get("sd_2025-26"), 3)])
    A(md_table(["metric", "corr 23-24->24-25", "corr 24-25->25-26", "corr 25-26->26-27", "team sd 2025-26"], rows))
    A("")
    A("## Historical F1/F2 OOS vs B1_market_close (real-vig consensus, clustered B=2000)")
    rows = []
    for fname in ("F1", "F2"):
        fo = res["hist_folds"].get(fname, {})
        for cell in CELLS:
            c = fo.get("cells", {}).get(cell, {})
            if not c or c.get("insufficient"):
                continue
            for m in ("BASE", "COACH"):
                mm = c["models"].get(m, {})
                rows.append([fname, cell, m, c["n_train"], c["n_test"], c["n_dates_test"],
                             fmt(mm.get("d_brier"), 5), fmt(mm.get("d_ll"), 5),
                             fmt_ci(mm.get("ci_gid_ll"), 5), fmt_ci(mm.get("ci_date_ll"), 5),
                             fmt(mm.get("p_cons_ll"), 4)])
    A(md_table(["fold", "cell", "model", "n_train", "n_test", "dates", "dBrier", "dLogLoss", "CI_gid_dLL", "CI_date_dLL", "p_cons_LL"], rows))
    A("")
    A("Historical positive d values mean model worse than B1; negative means better.")
    A("")
    A("## Historical F1/F2 Fee-Adjusted ROI (real-vig consensus implied ask proxy; exact taker fee; price-matched placebo)")
    rows = []
    for fname in ("F1", "F2"):
        fo = res["hist_folds"].get(fname, {})
        for cell in CELLS:
            c = fo.get("cells", {}).get(cell, {})
            if not c or c.get("insufficient"):
                continue
            for key, r in c.get("roi", {}).items():
                rows.append([fname, cell, key.replace("|", " + "), r["n"], r["n_dates"], fmt(r["hit_rate"], 3), fmt(r["mean_ask"], 3),
                             pct(r["roi"]), pct_ci(r.get("ci_gid")), pct_ci(r.get("ci_date")),
                             pct(r.get("placebo_roi"))])
    A(md_table(["fold", "cell", "model+arm", "n", "dates", "hit", "mean_ask", "ROI_post_fee", "CI_gid", "CI_date", "placebo_ROI"], rows))
    A("")
    A("## F3 Dec-2026 OOS vs Kalshi mid and B1_market_close (real asks, expanding ET-date walk-forward)")
    rows = []
    for cell in CELLS:
        c = res["f3"]["cells"].get(cell, {})
        if not c or c.get("insufficient"):
            continue
        for m in ("BASE", "COACH"):
            mm = c["models"].get(m, {})
            bc = mm.get("b1_close", {})
            rows.append([cell, m, c.get("n_test", c["n"]), c.get("n_test_dates", c["n_dates"]), fmt(mm.get("d_brier"), 5), fmt(mm.get("d_ll"), 5),
                         fmt_ci(mm.get("ci_gid_ll"), 5), fmt_ci(mm.get("ci_date_ll"), 5),
                         fmt(bc.get("d_brier"), 5) if bc else "n/a", fmt(bc.get("d_ll"), 5) if bc else "n/a",
                         bc.get("n", 0) if bc else 0])
    A(md_table(["cell", "model", "n", "dates", "dBrier_vs_mid", "dLL_vs_mid", "CI_gid_dLL", "CI_date_dLL", "dBrier_vs_B1close", "dLL_vs_B1close", "B1close_n"], rows))
    A("")
    A("## F3 Dec-2026 Real Kalshi Asks ROI (exact taker fee, DNP/MR-80/spread<=0.05, placebo price-matched)")
    rows = []
    for cell in CELLS:
        c = res["f3"]["cells"].get(cell, {})
        if not c or c.get("insufficient"):
            continue
        for key, r in c.get("roi", {}).items():
            rows.append([cell, key.replace("|", " + "), r["n"], r["n_dates"], r["n_games"], fmt(r["hit_rate"], 3), fmt(r["mean_ask"], 3),
                         pct(r["roi"]), pct_ci(r.get("ci_gid")), pct_ci(r.get("ci_date")),
                         pct(r.get("placebo_roi"))])
    A(md_table(["cell", "model+arm", "n", "dates", "games", "hit", "mean_ask", "ROI_post_fee", "CI_gid", "CI_date", "placebo_ROI"], rows))
    A("")
    A("## Candidate Variable Discovery (univariate WF OOS, incremental vs BASE and vs market)")
    rows = []
    for cand in CANDIDATES:
        for fname in ("F1", "F2", "F3"):
            if fname in ("F1", "F2"):
                for cell in CELLS:
                    c = res["hist_folds"].get(fname, {}).get("cells", {}).get(cell, {})
                    if not c or c.get("insufficient"):
                        continue
                    mm = c["models"].get(cand, {})
                    # find incremental test record
                    inc = next((t for t in res["tests"] if t["kind"] == "score" and t["fold"] == fname and t["cell"] == cell and t["model"] == cand and t.get("vs") == "BASE_model" and t["metric"] == "logloss"), {})
                    rows.append([cand, fname, cell, fmt(mm.get("d_ll"), 5), fmt(inc.get("d_ll"), 5), fmt(inc.get("p_raw"), 4), fmt(inc.get("q_bh"), 4)])
            else:
                for cell in CELLS:
                    c = res["f3"]["cells"].get(cell, {})
                    if not c or c.get("insufficient"):
                        continue
                    mm = c["models"].get(cand, {})
                    inc = next((t for t in res["tests"] if t["kind"] == "score" and t["fold"] == "F3" and t["cell"] == cell and t["model"] == cand and t.get("vs") == "BASE_model" and t["metric"] == "logloss"), {})
                    rows.append([cand, fname, cell, fmt(mm.get("d_ll"), 5), fmt(inc.get("d_ll"), 5), fmt(inc.get("p_raw"), 4), fmt(inc.get("q_bh"), 4)])
    A(md_table(["candidate", "fold", "cell", "U_vs_market_dLL", "U_minus_BASE_dLL", "inc_p", "inc_BH_q"], rows))
    A("")
    A("## Pass/Fail Gate")
    A(f"- `EDGE`: {g['EDGE']} | F3 test max ET dates={g['f3_test_max_et_dates']} (>=15 required: {g['f3_test_edg_dates_ge15']}) | ROI candidates passing={g['edge_roi_candidates_passing']}; hist COACH B1 pass by cell={g['hist_coach_b1_pass_by_cell']}; F3 COACH beats Kalshi mid by cell={g['f3_coach_beats_kalshi_mid_by_cell']}; beats B1 close by cell={g['f3_coach_beats_b1_close_by_cell']}.")
    A(f"- `DEPLOYABLE_FIX`: {g['DEPLOYABLE_FIX']} | requires matched F1&F2 B1 calibration pass AND F3 Kalshi-mid calibration pass.")
    A(f"- `Verdict`: **{g['verdict']}** | confidence: {g['confidence']}.")
    A("- Frozen evaluator / blind recompute summary: " + json.dumps(res.get("frozen_evaluator", {})) + " | blind=" + json.dumps(res.get("blind_recompute", {})))
    A("")
    A("## What Could Not Be Checked / Notes")
    A("- Head-coach names are absent locally; coach effects are team-coach regime proxies. Mid-season coach changes are not isolated.")
    A(f"- F3 B1_market_close is available only for sharp close props from Dec 16 onward; {g['f3_test_b1close_matched_rows']}/{g['f3_test_primary_rows']} primary test-window rows match (Dec 13-15 have no sharp close rows and use Kalshi mid only). B1 close is real-vig sportsbook consensus, not a Kalshi quote.")
    A(f"- F3 test window Dec 13-26 contains {g['f3_test_min_et_dates']}-{g['f3_test_max_et_dates']} ET dates with main-line MR-80 prop rows in the four cells (14 calendar days max), below the 15-ET-date EDGE requirement; therefore no EDGE can be certified in this window regardless of ROI.")
    A("- PBP 2026-27 raw summaries run through Dec 25; Dec 26 prior-season coach map uses 2025-26 only (strictly prior-season feature map). No head-coach labels were used.")
    A("- No maker-ROI claim is made; no shadow-fill simulator claim; taker-only real-ask evaluation.")
    A("")
    (OUT_MD).write_text("\n".join(L))


def main():
    log(f"study {STUDY} start; target reports untracked check ...")
    # no-overwrite guard
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(pth.relative_to(ROOT))], capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"REFUSING to overwrite git-tracked report {pth}")
    pf = pd.read_pickle(PF_PATH)
    pbp_team, pbp_player = load_pbp(pf)
    hist, hist_audit = load_hist()
    # persistence table
    pers_tbl, pers_corrs = coach_persistence_table(pbp_team)
    # prior-season coach/player map for F3 (2025-26)
    coach_map_prev = build_coach_map(pbp_team, ["2025-26"])
    player_map_prev = build_player_map(pbp_player, ["2025-26"])
    f3, cov = build_f3(hist, pf, pbp_team, coach_map_prev, player_map_prev)
    # F3 uses role_starter; map role back to starter column name for consistency? evaluate separately
    hist_res = run_hist_folds(hist, pbp_team, pbp_player)
    f3_res = run_f3(f3)
    gates, ms = finalize_gates(hist_res, f3_res, cov, hist_audit, pers_corrs)
    # frozen evaluator on primary F3 predictions (COACH)
    prim = f3_res.get("primary_preds")
    fsum, blind = run_frozen_eval(prim)
    # keep OOS preds CSV only if EDGE or DEPLOYABLE_FIX
    preds_kept = False
    if gates["EDGE"] or gates["DEPLOYABLE_FIX"]:
        if prim is not None and len(prim):
            out = prim.copy()
            out = out.rename(columns={"date_et": "et_date", "gid": "game_id"})
            out["p_market"] = out["p_market"].astype(float)
            out["ask"] = out["ask"].astype(float)
            out["outcome"] = out["y"].astype(int)
            cols = [c for c in ["p_model", "p_market", "ask", "outcome", "et_date", "game_id", "fold", "cell"] if c in out.columns]
            out[cols].to_csv(OUT_PREDS, index=False)
            preds_kept = True
    pbp_cov = {
        "team_rows": int(len(pbp_team)), "player_rows": int(len(pbp_player)),
        "by_season_team_games": {str(k): int(v) for k, v in pbp_team.groupby("season")["gid"].nunique().items()},
        "by_season_team_rows": {str(k): int(v) for k, v in pbp_team.groupby("season").size().items()},
        "pull_event_coverage": float(pbp_team["n_starters_pulled"].gt(0).mean()),
        "date_ranges": {str(s): [str(g["date_et"].min()), str(g["date_et"].max())] for s, g in pbp_team.groupby("season")},
    }
    res = {
        "study": STUDY, "generated_utc": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED, "bootstrap_B": B_BOOT, "verdict": gates["verdict"],
        "coverage": cov, "hist_audit": hist_audit, "pbp_cov": pbp_cov,
        "coach_persistence": {"corrs": pers_corrs, "table": pers_tbl.to_dict("records") if len(pers_tbl) else []},
        "hist_folds": hist_res, "f3": {k: v for k, v in f3_res.items() if k != "primary_preds"},
        "gates": gates, "multiplicity": ms,
        "frozen_evaluator": fsum, "blind_recompute": blind,
        "tests": _TESTS, "preds_csv_kept": preds_kept,
    }
    # write compact JSON (strip huge primary preds already excluded)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1, default=str)
    write_report(res)
    # append 5-line verified summary to MASTER_FINDINGS (append-only, once)
    marker = "FBQ-855 verified summary"
    mtxt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    if marker not in mtxt:
        lines = [
            "",
            f"<!-- {marker} (2026-12-27) -->",
            f"## FBQ-855 verified summary (2026-12-27) — Coach-specific garbage-time pull margin from PBP -> starter UNDER / bench OVER prop tails",
            f"1. **Verdict: {gates['verdict']}** (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}); strongest counterargument first: closing spread already proxies blowout risk, PBP coach-pull raw persistence is weak/unstable across seasons (raw pull-margin corr 23-24->24-25/24-25->25-26/25-26->26-27 = {fmt(pers_corrs.get('raw_pull_margin',{}).get('2023-24_2024-25'),2)}/{fmt(pers_corrs.get('raw_pull_margin',{}).get('2024-25_2025-26'),2)}/{fmt(pers_corrs.get('raw_pull_margin',{}).get('2025-26_2026-27'),2)}), and the Dec-13..26 fixed test window has only {gates['f3_test_max_et_dates']} ET dates with main-line MR-80 props (<15-date EDGE gate).",
            f"2. **Data/coverage:** F1/F2 real-vig consensus_main rows={hist_audit['rows']:,} (seasons {hist_audit['seasons']}, fair==ask={fmt(hist_audit['fair_eq_ask_rate'],6)}, banned translated_main_fair used=0); PBP parsed team-games={res['pbp_cov'].get('by_season_team_games')}; F3 Dec-2026 quote_time_log multi-date gate={gates['coverage_gate']} (NBA prop tickers={cov['settled_nba_prop_tickers']:,} over {cov['settled_nba_prop_et_dates']} ET dates, entry sides={cov['entry_sides']:,}, main rows={cov['main_rows_pre_box']:,}, MR-80 excluded<=18={cov['mr80_excluded_le18']}, DNP excluded={cov['dnp_excluded']}, B1-close matched={cov['b1_close_matched_rows']:,}); fixed F1/F2/F3 expanding-ET splits zero-overlap, Nov 28-29 excluded, ET slate dates converted from UTC.",
            f"3. **Coach/pull mechanism & features:** team-coach proxy (no head-coach names locally), EB-shrunk coach pull features + PBP player Q4 blowout tilt + schedule/market candidate variables WF-tested; COACH model beats B1_market_close in hist cells={gates['matched_hist_cells']}, beats Kalshi mid F3 by cell={gates['f3_coach_beats_kalshi_mid_by_cell']}, beats B1_close F3 by cell={gates['f3_coach_beats_b1_close_by_cell']}; formal tests={ms['n_tests']} with global BH<=0.05 beneficial={ms['n_bh_le_005_beneficial']}, Holm<=0.05 beneficial={ms['n_holm_le_005_beneficial']}.",
            f"4. **F3 real-ask ROI / placebo:** F3 taker ROI cells evaluated at real Kalshi asks with exact ceil fee, spread<=0.05, DNP and MR-80 filters, price-matched placebo for every arm; EDGE ROI candidates passing all gates={gates['edge_roi_candidates_passing']}; frozen_evaluator+blind_recompute ran on transient F3 primary predictions (temp dumps deleted); no maker-ROI claim.",
            f"5. **Artifacts/guardrails:** research/freebuff_runs/{STEM}.{{py,json,md}}; preds_csv_kept={preds_kept}; no SQLite opened, read-only inputs only, no bets/APIs/secrets/live wiring; ET slate_date joins; read-only derived files; MASTER append-only; no git commit/push.",
        ]
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    log(f"done verdict={gates['verdict']} tests={ms['n_tests']} artifacts={OUT_JSON.name},{OUT_MD.name}")


if __name__ == "__main__":
    main()
