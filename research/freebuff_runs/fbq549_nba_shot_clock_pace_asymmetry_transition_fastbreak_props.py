"""FBQ-549: NBA Transition & Fast-Break Frequency Asymmetry
(Opponent Live-Ball Turnover Rate x Wing Transition Share) -> PTS & 3PM YES (35-70c).

Research only: zero live wiring, zero betting/API calls, read-only SQLite (?mode=ro),
no credential reads, no git push. All outputs inside research/freebuff_runs/.

Heavy compute: Python + NumPy + SciPy + DuckDB. Compact JSON/MD summary only.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import shutil
import sqlite3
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
from scipy.special import expit, gammaln
from scipy.stats import nbinom, norm

T0 = time.time()
STUDY = "FBQ-549"
STEM = "fbq549_nba_shot_clock_pace_asymmetry_transition_fastbreak_props"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq549_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
ODDS_HIST = ROOT / "data/odds_hist.db"
FS_BASE = HERE / "fs_nba_base.parquet"
BOX_CACHE_491 = HERE / "fbq491_work/box_all.pkl"
PF_PKL = ROOT / "data/nba_factors/player_features.pkl"
BOX_DIRS = [ROOT / "data/raw/nba_v2/box", ROOT / "data/raw/nba_box"]
PBP_DIR = ROOT / "data/nba_factors/summary_slim"
PBP26 = ROOT / "research/ideas/data_dig/clean/nba_stats_pbp_2026-10-21_2026-11-30.parquet"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"

SEED = 5492026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
PROP_SERIES = ["KXNBAPTS", "KXNBA3PT"]
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBA3PT": "tpm"}
STATS = ["pts", "tpm"]
BANDS = [("all_alt", None), ("band35_70", (0.35, 0.70))]


def log(msg):
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


# Import reusable FBQ-491 helpers (definitions only; main() is guarded).
sys.path.insert(0, str(HERE))
import fbq491_nba_hidden_lock_blitz_trap_short_roll_assists as F  # noqa: E402

F.WORK = WORK
F.F3_CACHE = WORK / "f3_panel.pkl"
F.BOX_CACHE = BOX_CACHE_491 if BOX_CACHE_491.exists() else (WORK / "box_all.pkl")
F.SEED = SEED
F.B_BOOT = B_BOOT
F.MIN_CELL_N = MIN_CELL_N
F.PROP_SERIES = PROP_SERIES
F.SERIES_STAT = SERIES_STAT
F.SHADOW_SIM = SHADOW_SIM
F.MAKER_SIM = str(MAKER_SIM)
F.MASTER = MASTER
F.QUOTE_LOG = QUOTE_LOG
F.RESULTS = RESULTS
F.SPREAD_MAX = SPREAD_MAX
F.NOV_EXCL = NOV_EXCL
TESTS = []
F.TESTS = TESTS
_SEED_CTR = [0]
F._SEED_CTR = _SEED_CTR

norm_name = F.norm_name
utc_to_et_date = F.utc_to_et_date
logit = F.logit
taker_fee = F.kalshi_fee
bh_adjust = F.bh_adjust
holm_adjust = F.holm_adjust
boot_roi = F.boot_roi
boot_delta = F.boot_delta
boot_as_diff = F.boot_as_diff
loss_vals = F.loss_vals
fit_resid_logit = F.fit_resid_logit
predict_resid_logit = F.predict_resid_logit
fit_nb2_alpha = F.fit_nb2_alpha
nb2_sf = F.nb2_sf
fit_feature_scaler = F.fit_feature_scaler
apply_feature_scaler = F.apply_feature_scaler


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


# ---------------------------------------------------------------------------
# LEAGUE / TEAM NORMALIZATION
# ---------------------------------------------------------------------------
TRI_MAP = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH",
           "WAS": "WSH", "CHO": "CHA", "PHO": "PHX"}


def _norm_team(s):
    s = str(s).strip().upper()
    return TRI_MAP.get(s, s)


# ---------------------------------------------------------------------------
# HISTORICAL DATA
# ---------------------------------------------------------------------------
def load_fs_base_549():
    cols = ["gid", "pid", "date_et", "season", "stat", "player", "team", "opp", "line", "actual",
            "min", "posg_pf", "n_prior", "mean_stat", "sd_stat", "min_mean", "rest_days", "b2b",
            "games_last7", "dvp_stat", "pace_game", "t_pace", "ot_pace", "t_net_rtg", "ot_net_rtg",
            "home", "prior_over_main"]
    fs = pd.read_parquet(FS_BASE, columns=cols)
    fs = fs[fs["stat"].isin(["pts", "tpm"]) & fs["actual"].notna() & (fs["min"] >= 1)].copy()
    fs["gid"] = fs["gid"].astype(str)
    fs["pid"] = fs["pid"].astype(str)
    fs["season"] = fs["season"].astype(str)
    fs["nk"] = fs["player"].map(norm_name)
    log(f"fs_nba_base rows={len(fs):,} by_season_stat={fs.groupby(['season','stat']).size().to_dict()}")
    return fs


def am2imp(price):
    p = np.asarray(price, dtype=float)
    dec = np.where(p > 0, p / 100.0 + 1.0,
                   np.where(p < 0, 100.0 / np.where(p < 0, -p, np.nan) + 1.0, np.nan))
    return np.where(np.isfinite(dec) & (dec > 1.0), 1.0 / dec, np.nan)


def load_odds_alt_consensus_549():
    log("loading read-only odds_hist.db NBA PTS/3PM alt-rung consensus (>=2 books) ...")
    s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
    q = """
        SELECT market, player, line, over_price, under_price, book, commence_time, snapshot_ts
        FROM prop_lines
        WHERE sport='basketball_nba' AND market IN ('player_points','player_threes')
          AND commence_time >= '2023-10-01' AND commence_time < '2026-07-01'
    """
    df = pd.read_sql_query(q, s)
    s.close()
    df["ts"] = pd.to_datetime(df["commence_time"], utc=True, errors="coerce")
    df["date_et"] = df["ts"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["snap_ts"] = pd.to_datetime(df["snapshot_ts"], utc=True, errors="coerce")
    df = df[df["date_et"].notna() & df["line"].notna()
            & df["over_price"].notna() & df["under_price"].notna()].copy()
    df["stat"] = df["market"].map({"player_points": "pts", "player_threes": "tpm"})
    df["nk"] = df["player"].map(norm_name)
    io = am2imp(df["over_price"].to_numpy(float))
    iu = am2imp(df["under_price"].to_numpy(float))
    ok = np.isfinite(io) & np.isfinite(iu) & (io > 0.01) & (io < 0.99) & (iu > 0.01) & (iu < 0.99)
    df = df.loc[ok].copy()
    io = io[ok]; iu = iu[ok]
    df["fair_over"] = io / (io + iu)
    df["imp_over"] = io
    line2 = df["line"].to_numpy(float) * 2.0
    half_ok = (np.abs(line2 - np.round(line2)) < 1e-6) & ((np.round(line2).astype(int) % 2) == 1)
    df = df.loc[half_ok].copy()
    df["N"] = np.round(df["line"].to_numpy(float) + 0.5).astype(int)
    df = df.sort_values(["stat", "nk", "date_et", "line", "book", "snap_ts"])
    close_bl = df.groupby(["stat", "nk", "date_et", "line", "book"], as_index=False).tail(1)
    close = close_bl.groupby(["stat", "nk", "date_et", "line", "N"], as_index=False).agg(
        market_p_close=("fair_over", "mean"),
        imp_over_close=("imp_over", "mean"),
        n_books_close=("book", "nunique"))
    close = close[close["n_books_close"] >= 2].copy()
    log(f"odds_hist alt consensus rows={len(close):,} by_stat={close.groupby('stat').size().to_dict()}")
    audit = dict(
        source="data/odds_hist.db prop_lines (read-only URI ?mode=ro)",
        n_rows_raw=int(len(df)), n_books_distinct=int(df["book"].nunique()),
        consensus_rows=int(len(close)), n_books_min=2,
        frac_over_under_sum_gt_1=float((io + iu > 1.0).mean()) if len(io) else None,
        note=("per-book devig fair_over=io/(io+iu) at latest snapshot (closing), averaged across >=2 books; "
              "zero translated_main_fair or synthetic fair==ask rows used."))
    return dict(close=close, audit=audit)


# ---------------------------------------------------------------------------
# PBP TRANSITION / FAST-BREAK FEATURES
# ---------------------------------------------------------------------------
SHOT_KEYS = ("shot", "layup", "dunk", "hook", "floater", "tip", "heave")


def _clock_sec_espn(c):
    if c is None:
        return None
    s = str(c).strip()
    if ":" in s:
        try:
            a, b = s.split(":", 1)
            return float(a) * 60.0 + float(b)
        except Exception:
            return None
    try:
        return float(s)
    except Exception:
        return None


def _clock_sec_stats(c):
    if c is None:
        return None
    s = str(c).strip()
    m = re.match(r"^PT(?:(\d+)M)?([\d.]+)S$", s)
    if m:
        mm = float(m.group(1)) if m.group(1) else 0.0
        return mm * 60.0 + float(m.group(2))
    return _clock_sec_espn(s)


def parse_pbp_summary_transition():
    """Parse 2025-26 ESPN summary_slim PBP JSONs -> team + player transition rows."""
    files = sorted(glob.glob(str(PBP_DIR / "*.json")))
    log(f"parsing PBP summary_slim transition ({len(files)} files) ...")
    team_rows = []
    player_rows = []
    for f in files:
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        date_et = utc_to_et_date(o.get("date"))
        if not date_et:
            continue
        gid = str(o.get("id"))
        comps = {str(c.get("id")): _norm_team(c.get("abbr")) for c in o.get("competitors", []) or []}
        abbrs = [v for v in comps.values() if v]
        if len(set(abbrs)) < 2:
            continue
        agg = {ab: dict(season_label="2025-26" if date_et < "2026-06-01" else "2026-27",
                        gid=gid, date_et=date_et, team=ab, n_plays=0, off_shots=0,
                        off_three=0, off_made=0, off_three_made=0, def_live_tov=0,
                        trans_shots=0, trans_three=0, trans_three_made=0, trans_made=0,
                        trans_pts=0.0) for ab in abbrs}
        pl_agg = {}
        last_force = {}  # team -> (period, clock_sec)
        for p in o.get("plays", []) or []:
            tm = comps.get(str(p.get("tm")))
            if tm not in agg:
                continue
            opp = [a for a in abbrs if a != tm][0]
            period = p.get("p")
            csec = _clock_sec_espn(p.get("c"))
            t = str(p.get("t") or "").lower()
            x = str(p.get("x") or "").lower()
            agg[tm]["n_plays"] += 1
            is_free_throw = ("free throw" in t) or ("free throw" in x)
            is_shot = (not is_free_throw) and any(k in t for k in SHOT_KEYS)
            is_made = ("makes" in x) or ("made" in x)
            is_three = (("three point" in x) or ("3pt" in x) or ("3-point" in x)
                        or ("three-point" in x))
            if ("turnover" in t or "turnover" in x) and not is_free_throw:
                live = (("steal" in x) or ("bad pass" in x) or ("bad pass" in t)
                        or ("lost ball" in x) or ("lost ball" in t))
                if live and not ("offensive foul" in t or "offensive foul" in x
                                 or "shot clock" in t or "traveling" in t
                                 or "out of bounds" in t or "out of bounds" in x):
                    agg[opp]["def_live_tov"] += 1
                    if csec is not None:
                        last_force[opp] = (period, csec)
            if is_shot:
                agg[tm]["off_shots"] += 1
                if is_three:
                    agg[tm]["off_three"] += 1
                if is_made:
                    agg[tm]["off_made"] += 1
                    if is_three:
                        agg[tm]["off_three_made"] += 1
                pid = None
                ath = p.get("ath") or []
                if isinstance(ath, list) and len(ath) > 0:
                    pid = str(ath[0]) if str(ath[0]).strip() not in ("", "None", "nan") else None
                is_trans = False
                lf = last_force.get(tm)
                if lf is not None and csec is not None and lf[0] == period:
                    dt = lf[1] - csec
                    if 0.0 <= dt <= 8.0:
                        is_trans = True
                if is_trans:
                    pts = (3.0 if is_three else 2.0) if is_made else 0.0
                    agg[tm]["trans_shots"] += 1
                    agg[tm]["trans_made"] += 1 if is_made else 0
                    agg[tm]["trans_pts"] += pts
                    if is_three:
                        agg[tm]["trans_three"] += 1
                        if is_made:
                            agg[tm]["trans_three_made"] += 1
                # clear force after first shot attempt by this team
                if tm in last_force:
                    last_force[tm] = None
                if pid is not None:
                    key = (gid, date_et, tm, pid)
                    r = pl_agg.get(key)
                    if r is None:
                        r = dict(season_label=agg[tm]["season_label"], gid=gid,
                                 date_et=date_et, team=tm, pid=pid,
                                 shots=0, three=0, three_made=0,
                                 trans_shots=0, trans_three=0,
                                 trans_three_made=0, trans_pts=0.0)
                        pl_agg[key] = r
                    r["shots"] += 1
                    if is_three:
                        r["three"] += 1
                        if is_made:
                            r["three_made"] += 1
                    if is_trans:
                        r["trans_shots"] += 1
                        if is_three:
                            r["trans_three"] += 1
                            if is_made:
                                r["trans_three_made"] += 1
                        if is_made:
                            r["trans_pts"] += 3.0 if is_three else 2.0
        for ab in abbrs:
            opp = [a for a in abbrs if a != ab][0]
            r = agg[ab]; ro = agg[opp]
            row = dict(r)
            row.update(opp_plays=ro["n_plays"], opp_shots=ro["off_shots"],
                       opp_three=ro["off_three"], opp_made=ro["off_made"],
                       opp_three_made=ro["off_three_made"])
            row["live_tov_forced_rate"] = row["def_live_tov"] / max(row["opp_plays"], 1)
            row["trans_shot_rate"] = row["trans_shots"] / max(row["off_shots"], 1)
            row["trans_3pa_rate"] = row["trans_three"] / max(row["off_shots"], 1)
            row["trans_3pm_rate"] = row["trans_three_made"] / max(row["off_shots"], 1)
            row["trans_pts_rate"] = row["trans_pts"] / max(row["off_shots"], 1)
            row["trans_eff"] = row["trans_pts"] / max(row["trans_shots"], 1)
            team_rows.append(row)
        for key, r in pl_agg.items():
            r["trans_shot_share"] = r["trans_shots"] / max(r["shots"], 1)
            r["trans_3pa_share"] = r["trans_three"] / max(r["three"], 1)
            r["trans_3pm_rate"] = r["trans_three_made"] / max(r["shots"], 1)
            r["trans_pts_rate"] = r["trans_pts"] / max(r["shots"], 1)
            player_rows.append(r)
    tdf = pd.DataFrame(team_rows)
    pdf = pd.DataFrame(player_rows)
    log(f"PBP summary transition: team-games={len(tdf):,} games={tdf['gid'].nunique() if len(tdf) else 0} "
        f"player-games={len(pdf):,} players={pdf['pid'].nunique() if len(pdf) else 0}")
    return tdf, pdf


def _build_26_stats_pid_map(box_2026):
    """Map NBA stats player_id -> ESPN pid via team surname from PBP descriptions."""
    if box_2026 is None or not len(box_2026):
        return {}
    names = box_2026[["team", "pid", "name"]].dropna().drop_duplicates()
    SUF = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv", "v"}

    def sn_name(n):
        toks = [t for t in re.sub(r"[^A-Za-z\-\. ]", " ", str(n)).split() if t]
        toks = [t for t in toks if t.lower().strip(".") not in SUF]
        return toks[-1].lower() if toks else ""

    def sn_desc(d):
        toks = str(d).strip().split()
        if not toks:
            return ""
        return re.sub(r"[^A-Za-z\-]", "", toks[0]).replace(".", "").lower()

    roster = defaultdict(lambda: defaultdict(list))
    for r in names.itertuples(index=False):
        roster[str(r.team)][sn_name(r.name)].append(str(r.pid))
    return dict(roster=roster, sn_desc=sn_desc)


def parse_pbp_26_transition(box_2026):
    if not PBP26.exists():
        return pd.DataFrame(), pd.DataFrame()
    log("parsing 2026-27 stats PBP transition (Oct 21-Nov 30) ...")
    cols = ["nba_game_id", "game_date", "play_seq", "period", "clock", "action_type",
            "sub_type", "team_tricode", "player_id", "description"]
    p = pd.read_parquet(PBP26, columns=cols)
    p["date_et"] = p["game_date"].astype(str).str[:10]
    p["team"] = p["team_tricode"].map(lambda x: _norm_team(x) if pd.notna(x) else None)
    p = p[p["team"].notna()].copy()
    p = p.sort_values(["nba_game_id", "play_seq"]).reset_index(drop=True)
    # stats id -> ESPN pid mapping via surname + team
    mapinfo = _build_26_stats_pid_map(box_2026)
    roster = mapinfo.get("roster", {})
    sn_desc = mapinfo["sn_desc"] if "sn_desc" in mapinfo else (lambda x: "")
    pp = p[p["player_id"].notna()].copy()
    if len(pp):
        pp["sn"] = pp["description"].map(sn_desc)
        g = pp.groupby("player_id").agg(
            team=("team", lambda s: Counter(s).most_common(1)[0][0]),
            sn=("sn", lambda s: Counter(s).most_common(1)[0][0]))
        stats2espn = {}
        for sid, row in g.iterrows():
            cand = roster.get(row["team"], {}).get(row["sn"], [])
            if len(cand) == 1:
                stats2espn[int(sid)] = cand[0]
    else:
        stats2espn = {}
    log(f"2026-27 PBP stats player_id mapped={len(stats2espn):,}")

    gid_teams = p.groupby("nba_game_id")["team"].apply(lambda s: sorted(set(s))).to_dict()
    team_rows = []
    player_rows = []
    for gid, grp in p.groupby("nba_game_id", sort=False):
        teams = gid_teams.get(gid, [])
        if len(teams) < 2:
            continue
        date_et = str(grp["date_et"].iloc[0])
        agg = {ab: dict(season_label="2026-27", gid=str(gid), date_et=date_et, team=ab,
                        n_plays=0, off_shots=0, off_three=0, off_made=0, off_three_made=0,
                        def_live_tov=0, trans_shots=0, trans_three=0, trans_three_made=0,
                        trans_made=0, trans_pts=0.0) for ab in teams}
        pl_agg = {}
        last_force = {}
        for r in grp.itertuples(index=False):
            tm = r.team
            if tm not in agg:
                continue
            opp = [a for a in teams if a != tm][0]
            period = r.period
            csec = _clock_sec_stats(r.clock)
            at = str(r.action_type or "")
            st = str(r.sub_type or "")
            dl = str(r.description or "").lower()
            agg[tm]["n_plays"] += 1
            if at == "Turnover":
                live = (st in ("Bad Pass", "Lost Ball")) and ("out of bounds" not in st.lower())
                if live:
                    agg[opp]["def_live_tov"] += 1
                    if csec is not None:
                        last_force[opp] = (period, csec)
            if at in ("Made Shot", "Missed Shot", "Heave"):
                is_made = (at == "Made Shot") or ("makes" in dl)
                is_three = ("3pt" in dl)
                agg[tm]["off_shots"] += 1
                if is_three:
                    agg[tm]["off_three"] += 1
                if is_made:
                    agg[tm]["off_made"] += 1
                    if is_three:
                        agg[tm]["off_three_made"] += 1
                is_trans = False
                lf = last_force.get(tm)
                if lf is not None and csec is not None and lf[0] == period:
                    dt = lf[1] - csec
                    if 0.0 <= dt <= 8.0:
                        is_trans = True
                if is_trans:
                    m_pts = re.search(r"\((\d+)\s*PTS\)", str(r.description or ""))
                    pts = float(m_pts.group(1)) if m_pts else ((3.0 if is_three else 2.0) if is_made else 0.0)
                    agg[tm]["trans_shots"] += 1
                    agg[tm]["trans_made"] += 1 if is_made else 0
                    agg[tm]["trans_pts"] += pts if is_made else 0.0
                    if is_three:
                        agg[tm]["trans_three"] += 1
                        if is_made:
                            agg[tm]["trans_three_made"] += 1
                if tm in last_force:
                    last_force[tm] = None
                pid = None
                try:
                    if pd.notna(r.player_id):
                        pid = stats2espn.get(int(r.player_id))
                except Exception:
                    pid = None
                if pid is not None:
                    key = (str(gid), date_et, tm, str(pid))
                    rr = pl_agg.get(key)
                    if rr is None:
                        rr = dict(season_label="2026-27", gid=str(gid), date_et=date_et,
                                  team=tm, pid=str(pid), shots=0, three=0, three_made=0,
                                  trans_shots=0, trans_three=0, trans_three_made=0,
                                  trans_pts=0.0)
                        pl_agg[key] = rr
                    rr["shots"] += 1
                    if is_three:
                        rr["three"] += 1
                        if is_made:
                            rr["three_made"] += 1
                    if is_trans:
                        rr["trans_shots"] += 1
                        if is_three:
                            rr["trans_three"] += 1
                            if is_made:
                                rr["trans_three_made"] += 1
                        if is_made:
                            rr["trans_pts"] += 3.0 if is_three else 2.0
        for ab in teams:
            opp = [a for a in teams if a != ab][0]
            r = agg[ab]; ro = agg[opp]
            row = dict(r)
            row.update(opp_plays=ro["n_plays"], opp_shots=ro["off_shots"],
                       opp_three=ro["off_three"], opp_made=ro["off_made"],
                       opp_three_made=ro["off_three_made"])
            row["live_tov_forced_rate"] = row["def_live_tov"] / max(row["opp_plays"], 1)
            row["trans_shot_rate"] = row["trans_shots"] / max(row["off_shots"], 1)
            row["trans_3pa_rate"] = row["trans_three"] / max(row["off_shots"], 1)
            row["trans_3pm_rate"] = row["trans_three_made"] / max(row["off_shots"], 1)
            row["trans_pts_rate"] = row["trans_pts"] / max(row["off_shots"], 1)
            row["trans_eff"] = row["trans_pts"] / max(row["trans_shots"], 1)
            team_rows.append(row)
        for key, rr in pl_agg.items():
            rr["trans_shot_share"] = rr["trans_shots"] / max(rr["shots"], 1)
            rr["trans_3pa_share"] = rr["trans_three"] / max(rr["three"], 1)
            rr["trans_3pm_rate"] = rr["trans_three_made"] / max(rr["shots"], 1)
            rr["trans_pts_rate"] = rr["trans_pts"] / max(rr["shots"], 1)
            player_rows.append(rr)
    tdf = pd.DataFrame(team_rows)
    pdf = pd.DataFrame(player_rows)
    log(f"PBP 2026-27 transition: team-games={len(tdf):,} games={tdf['gid'].nunique() if len(tdf) else 0} "
        f"player-games={len(pdf):,} players={pdf['pid'].nunique() if len(pdf) else 0}")
    return tdf, pdf


PBP_TEAM_COLS = ["live_tov_forced_rate", "trans_shot_rate", "trans_3pa_rate",
                 "trans_3pm_rate", "trans_pts_rate", "trans_eff"]
PBP_PLAYER_COLS = ["trans_shot_share", "trans_3pa_share", "trans_3pm_rate",
                   "trans_pts_rate", "trans_3pm_pg", "trans_pts_pg"]
PBP_FEATS = [
    "opp_pbp_live_tov_10", "opp_pbp_trans_shot_rate_10", "opp_pbp_trans_3pa_rate_10",
    "opp_pbp_trans_3pm_rate_10", "opp_pbp_trans_pts_rate_10",
    "team_pbp_trans_shot_rate_10", "team_pbp_trans_3pa_rate_10", "team_pbp_trans_3pm_rate_10",
    "pbp_pl_trans_shot_share_10", "pbp_pl_trans_3pa_share_10",
    "pbp_pl_trans_3pm_rate_10", "pbp_pl_trans_pts_rate_10",
    "pbp_trans_asym", "pbp_trans_asym_style", "pbp_trans_x_3pa",
    "pbp_trans_x_wing_tpm", "pbp_trans_x_plshare", "pbp_trans_x_pl3pm",
    "pbp_fast_env",
]


def build_pbp_transition_roll(box):
    box_2026 = box[box["season_label"] == "2026-27"].copy() if "season_label" in box.columns else None
    st, sp = parse_pbp_summary_transition()
    t26, p26 = parse_pbp_26_transition(box_2026)
    tparts = [d for d in [st, t26] if d is not None and len(d)]
    pparts = [d for d in [sp, p26] if d is not None and len(d)]
    if not tparts:
        return dict(team=None, player=None, audit={})
    td = pd.concat(tparts, ignore_index=True)
    td["team"] = td["team"].map(_norm_team)
    td = td.drop_duplicates(["season_label", "gid", "team"])
    td = td.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    td["date_dt"] = pd.to_datetime(td["date_et"], errors="coerce")
    td["date_ord"] = td["date_dt"].map(lambda d: d.toordinal() if pd.notna(d) else np.nan)
    gt = td.groupby("team", sort=False)
    for c in PBP_TEAM_COLS:
        td[c] = pd.to_numeric(td[c], errors="coerce")
        td[f"{c}_10"] = gt[c].transform(lambda x: x.rolling(10, min_periods=2).mean())
    # causal cross-sectional prior-date z-score of live TOV forced (team defense)
    dd = td.groupby("date_et")["live_tov_forced_rate_10"].agg(["mean", "std"]).sort_index()
    pm = dd["mean"].shift(1).expanding().mean()
    ps = dd["std"].shift(1).expanding().mean()
    m = td["date_et"].map(pm)
    s = td["date_et"].map(ps)
    td["live_tov_forced_z"] = ((td["live_tov_forced_rate_10"] - m) / s.replace(0, np.nan)).fillna(0.0)
    team_out = td[["team", "date_et", "date_ord", "date_dt", "live_tov_forced_z"]
                  + [f"{c}_10" for c in PBP_TEAM_COLS]].copy()

    if pparts:
        pd_ = pd.concat(pparts, ignore_index=True)
        pd_["team"] = pd_["team"].map(_norm_team)
        pd_["pid"] = pd_["pid"].astype(str)
        pd_ = pd_.drop_duplicates(["gid", "pid"])
        pd_["trans_3pm_pg"] = pd_["trans_three_made"]
        pd_["trans_pts_pg"] = pd_["trans_pts"]
        pd_ = pd_.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
        pd_["date_dt"] = pd.to_datetime(pd_["date_et"], errors="coerce")
        pd_["date_ord"] = pd_["date_dt"].map(lambda d: d.toordinal() if pd.notna(d) else np.nan)
        gp = pd_.groupby("pid", sort=False)
        for c in PBP_PLAYER_COLS:
            pd_[c] = pd.to_numeric(pd_[c], errors="coerce")
            pd_[f"{c}_10"] = gp[c].transform(lambda x: x.rolling(10, min_periods=2).mean())
        player_out = pd_[["pid", "date_et", "date_ord", "date_dt"]
                         + [f"{c}_10" for c in PBP_PLAYER_COLS]].copy()
    else:
        player_out = None
    audit = dict(
        pbp_summary_team_games=int(len(st)), pbp_stats26_team_games=int(len(t26)),
        pbp_summary_player_games=int(len(sp)), pbp_stats26_player_games=int(len(p26)),
        pbp_team_dates=int(td["date_et"].nunique()),
        pbp_date_min=str(td["date_et"].min()), pbp_date_max=str(td["date_et"].max()),
        note=("live-ball TOV forced = steals + bad-pass/lost-ball TOV (non-dead-ball), "
              "transition shot = own shot <=8s after forced live-ball TOV; "
              "rolling prior-10 strictly earlier dates; 2025-26 summary_slim + 2026-27 Oct-Nov stats PBP."))
    log(f"PBP transition roll: team_rows={len(team_out):,} dates={audit['pbp_date_min']}..{audit['pbp_date_max']} "
        f"player_rows={len(player_out) if player_out is not None else 0:,}")
    return dict(team=team_out, player=player_out, audit=audit)


# ---------------------------------------------------------------------------
# FEATURE FRAME + TRANSITION FEATURES (BOX + PBP)
# ---------------------------------------------------------------------------
FEAT_SETS = {
    "hist": [
        "min_5", "min_10", "min_20", "pts_5", "pts_10", "pts_20", "ast_5", "ast_10", "ast_20",
        "pts36_5", "pts36_10", "pts36_20", "tpm_5", "tpm_10", "tpm_20", "tpm36_10",
        "tov_10", "stl_10", "fga_10", "fta_10", "usage_10",
        "pts_share_10", "min_share_10", "pts_sd10", "tpm_sd10", "min_sd10",
        "n_prior_games", "rest_days", "b2b", "games_last7",
        "team_pace_10", "team_tpa_rate_10", "opp_pace_10", "opp_allow_tpa_rate_10",
        "opp_allow_ast_per_fgm_10", "is_g", "is_f", "is_c", "starter",
        "pl_tpa_rate_10", "pl_tpm36_10", "pl_stl36_10", "pl_fta_rate_10",
    ],
    "trans": [
        "opp_live_tov_box_10", "opp_def_stl100_10", "opp_def_tovforced100_10",
        "team_live_tov_box_10", "is_wing", "pl_wing_trans_10",
        "trans_asym_box", "trans_asym_box_z", "opp_live_tov_z",
        "opp_live_tov_x_tpa", "opp_live_tov_x_tpm36", "opp_live_tov_x_wing",
        "opp_live_tov_x_pts36", "opp_live_tov_x_stl36",
    ],
    "creative": [
        "trans_asym_3pa", "trans_asym_wing_tpm", "fastbreak_env_box",
        "wing_fastbreak_slope", "fastbreak_env_frac", "trans_asym_x_pace",
    ],
}
FEAT_GROUPS = {
    "hist": FEAT_SETS["hist"],
    "trans": FEAT_SETS["hist"] + FEAT_SETS["trans"],
    "full": FEAT_SETS["hist"] + FEAT_SETS["trans"] + FEAT_SETS["creative"],
}
PBP_GROUP_FEATS = FEAT_GROUPS["full"] + PBP_FEATS
ALL_GRPS = ["hist", "trans", "full"]


def _prior_z_by_date(df, col, date_col="date_et"):
    dd = df.groupby(date_col)[col].agg(["mean", "std"]).sort_index()
    pm = dd["mean"].shift(1).expanding().mean()
    ps = dd["std"].shift(1).expanding().std()
    m = df[date_col].map(pm)
    s = df[date_col].map(ps)
    return ((pd.to_numeric(df[col], errors="coerce") - m) / s.replace(0, np.nan)).fillna(0.0)


def add_transition_features_549(f, box, pbp_pack):
    log("adding transition/fast-break features (box proxy + PBP) ...")
    f = f.copy()
    # ---- extra causal player prior-10 box features ----
    b = box.copy()
    b["played"] = ((b["dnp"] == 0) & (b["min"] > 0)).astype(int)
    b = b[b["played"] == 1].copy()
    b["min_c"] = b["min"].clip(lower=1.0)
    b["tpa_rate"] = b["tpa"] / b["fga"].clip(lower=1.0)
    b["fta_rate"] = b["fta"] / b["fga"].clip(lower=1.0)
    b["tpm36"] = 36.0 * b["tpm"] / b["min_c"]
    b["stl36"] = 36.0 * b["stl"] / b["min_c"]
    b["tpa36"] = 36.0 * b["tpa"] / b["min_c"]
    b["pts36"] = 36.0 * b["pts"] / b["min_c"]
    b = b.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    gb = b.groupby("pid", sort=False)
    ex = b[["gid", "pid"]].copy()
    for c in ["tpa_rate", "fta_rate", "tpm36", "stl36", "pts36", "tpa36"]:
        ex[f"pl_{c}_10"] = gb[c].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean()).to_numpy(float)
    ex["tpm_sd10"] = gb["tpm"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).std()).to_numpy(float)
    f = f.merge(ex, on=["gid", "pid"], how="left")

    # ---- box-derived transition asymmetry proxy (all seasons) ----
    def c(name, default=np.nan):
        if name in f.columns:
            return pd.to_numeric(f[name], errors="coerce")
        return pd.Series(default, index=f.index, dtype=float)

    f["is_wing"] = ((c("is_g").fillna(0.0) + c("is_f").fillna(0.0)) > 0.5).astype(float)
    opp_live = c("opp_def_stl100_10") + c("opp_def_tovforced100_10")
    team_live = c("team_def_stl100_10") + c("team_def_tovforced100_10")
    f["opp_live_tov_box_10"] = opp_live
    f["team_live_tov_box_10"] = team_live
    pl_tpm36 = c("pl_tpm36_10").fillna(0.0)
    pl_stl36 = c("pl_stl36_10").fillna(0.0)
    pl_pts36 = c("pts36_10").fillna(0.0)
    pl_tpa = c("pl_tpa_rate_10").fillna(0.0)
    pl_wing_trans = f["is_wing"] * (0.5 * pl_tpm36 + 0.5 * pl_stl36 + 0.25 * pl_pts36)
    f["pl_wing_trans_10"] = pl_wing_trans
    ol = opp_live.fillna(opp_live.median())
    f["trans_asym_box"] = ol * pl_wing_trans
    f["trans_asym_box_z"] = _prior_z_by_date(f.assign(_col=f["trans_asym_box"]), "_col")
    f["opp_live_tov_z"] = _prior_z_by_date(f.assign(_col=ol), "_col")
    f["opp_live_tov_x_tpa"] = ol * pl_tpa
    f["opp_live_tov_x_tpm36"] = ol * pl_tpm36
    f["opp_live_tov_x_wing"] = ol * f["is_wing"]
    f["opp_live_tov_x_pts36"] = ol * pl_pts36
    f["opp_live_tov_x_stl36"] = ol * pl_stl36
    f["trans_asym_3pa"] = ol * f["is_wing"] * pl_tpa
    f["trans_asym_wing_tpm"] = ol * f["is_wing"] * pl_tpm36
    f["fastbreak_env_box"] = (f["opp_live_tov_z"] >= 0.25).astype(float)
    f["wing_fastbreak_slope"] = f["fastbreak_env_box"] * f["is_wing"] * pl_tpm36
    f["fastbreak_env_frac"] = f["fastbreak_env_box"] * pl_tpa
    f["trans_asym_x_pace"] = f["trans_asym_box"] * c("team_pace_10").fillna(c("team_pace_10").median())

    # ---- attach PBP team + player transition rolls (strictly prior dates) ----
    team_roll = pbp_pack.get("team") if pbp_pack else None
    player_roll = pbp_pack.get("player") if pbp_pack else None
    f["date_dt"] = pd.to_datetime(f["date_et"].astype(str), errors="coerce")
    f["date_ord"] = f["date_dt"].map(lambda d: d.toordinal() if pd.notna(d) else np.nan)
    f = f.sort_values(["date_ord", "gid", "pid"]).reset_index(drop=True)

    def attach_team_roll(base, team_col, prefix):
        if team_roll is None or not len(team_roll):
            for c_ in PBP_TEAM_COLS:
                base[f"{prefix}_{c_}_10"] = np.nan
            return base
        tr = team_roll.rename(columns={"team": "_tmkey"}).copy()
        ren = {f"{c_}_10": f"{prefix}_{c_}_10" for c_ in PBP_TEAM_COLS}
        tr = tr.rename(columns=ren)
        tr = tr.rename(columns={"live_tov_forced_z": f"{prefix}_live_tov_z"})
        tr = tr.rename(columns={"_tmkey": team_col})
        keep = [team_col, "date_ord"] + list(ren.values()) + [f"{prefix}_live_tov_z"]
        tr = tr[keep].dropna(subset=["date_ord"]).sort_values("date_ord")
        base = base.sort_values("date_ord")
        merged = pd.merge_asof(base, tr, on="date_ord", by=team_col,
                               direction="backward", allow_exact_matches=False)
        return merged

    f = attach_team_roll(f, "team", "team_pbp")
    f = attach_team_roll(f, "opp", "opp_pbp")
    # friendly names for opp/team columns
    f["opp_pbp_live_tov_10"] = pd.to_numeric(f.get("opp_pbp_live_tov_forced_rate_10"), errors="coerce")
    f["team_pbp_trans_shot_rate_10"] = pd.to_numeric(f.get("team_pbp_trans_shot_rate_10"), errors="coerce")
    f["team_pbp_trans_3pa_rate_10"] = pd.to_numeric(f.get("team_pbp_trans_3pa_rate_10"), errors="coerce")
    f["team_pbp_trans_3pm_rate_10"] = pd.to_numeric(f.get("team_pbp_trans_3pm_rate_10"), errors="coerce")
    f["opp_pbp_trans_shot_rate_10"] = pd.to_numeric(f.get("opp_pbp_trans_shot_rate_10"), errors="coerce")
    f["opp_pbp_trans_3pa_rate_10"] = pd.to_numeric(f.get("opp_pbp_trans_3pa_rate_10"), errors="coerce")
    f["opp_pbp_trans_3pm_rate_10"] = pd.to_numeric(f.get("opp_pbp_trans_3pm_rate_10"), errors="coerce")
    f["opp_pbp_trans_pts_rate_10"] = pd.to_numeric(f.get("opp_pbp_trans_pts_rate_10"), errors="coerce")
    f["opp_pbp_live_tov_z"] = pd.to_numeric(f.get("opp_pbp_live_tov_z"), errors="coerce").fillna(0.0)

    # player PBP prior roll (strictly prior dates by pid)
    if player_roll is not None and len(player_roll):
        pr = player_roll.copy()
        ren = {f"{c_}_10": f"pbp_pl_{c_}_10" for c_ in PBP_PLAYER_COLS}
        pr = pr.rename(columns=ren)
        pr["pid"] = pr["pid"].astype(str)
        pr = pr[["pid", "date_ord"] + list(ren.values())].dropna(subset=["date_ord"]).sort_values("date_ord")
        f["pid"] = f["pid"].astype(str)
        f = f.sort_values("date_ord")
        f = pd.merge_asof(f, pr, on="date_ord", by="pid", direction="backward",
                          allow_exact_matches=False)
    else:
        for c_ in PBP_PLAYER_COLS:
            f[f"pbp_pl_{c_}_10"] = np.nan

    f["pbp_trans_asym"] = (f["opp_pbp_live_tov_10"] * f["pbp_pl_trans_3pa_share_10"].fillna(0.0))
    f["pbp_trans_asym_style"] = (f["opp_pbp_live_tov_10"] * f["pl_wing_trans_10"].fillna(0.0))
    f["pbp_trans_x_3pa"] = (f["opp_pbp_trans_3pm_rate_10"] * f["pl_tpa_rate_10"].fillna(0.0))
    f["pbp_trans_x_wing_tpm"] = (f["opp_pbp_live_tov_10"] * f["is_wing"] * f["pl_tpm36_10"].fillna(0.0))
    f["pbp_trans_x_plshare"] = (f["opp_pbp_live_tov_10"] * f["pbp_pl_trans_shot_share_10"].fillna(0.0))
    f["pbp_trans_x_pl3pm"] = (f["opp_pbp_trans_3pm_rate_10"] * f["pbp_pl_trans_3pm_rate_10"].fillna(0.0))
    f["pbp_fast_env"] = (f["opp_pbp_live_tov_z"] >= 0.25).astype(float)
    f = f.sort_values(["date_et", "gid", "pid"]).reset_index(drop=True)
    log(f"transition features added: cols={f.shape[1]} pbp_cov_opp_live_tov="
        f"{float(f['opp_pbp_live_tov_10'].notna().mean()):.3f} "
        f"pbp_cov_player={float(f['pbp_pl_trans_3pa_share_10'].notna().mean()):.3f}")
    return f


# ---------------------------------------------------------------------------
# HISTORICAL PANEL
# ---------------------------------------------------------------------------
def build_hist_panel_549(fs_base, odds, feats):
    log("building historical alt-rung panel (odds_hist real-vig consensus x fs_nba_base x causal features) ...")
    close = odds["close"].copy()
    fs = fs_base.rename(columns={"line": "main_line"}).copy()
    m = fs.merge(close, on=["stat", "nk", "date_et"], how="inner", suffixes=("", "_odd"))
    m["is_alt"] = (np.abs(m["line"].to_numpy(float) - m["main_line"].to_numpy(float)) > 1e-6)
    m = m[m["is_alt"]].copy()
    allf = [c for c in dict.fromkeys([x for g in FEAT_GROUPS.values() for x in g] + PBP_GROUP_FEATS)
            if c != "min"]
    feat_keep = ["gid", "pid"] + [c for c in allf if c in feats.columns]
    feat_keep = list(dict.fromkeys(feat_keep))
    ff = feats[feat_keep].drop_duplicates(["gid", "pid"]).copy()
    m = m.drop(columns=[c for c in ["posg_pf"] if c in m.columns], errors="ignore")
    m = m.merge(ff, on=["gid", "pid"], how="left", suffixes=("", "_f"))
    m["gid"] = m["gid"].astype(str)
    m["pid"] = m["pid"].astype(str)
    m["season_label"] = m["season"].astype(str)
    m["y_yes"] = (m["actual"].to_numpy(float) >= m["N"].to_numpy(int)).astype(float)
    m["market_logit"] = logit(m["market_p_close"])
    m = m[(m["market_p_close"] > 0.002) & (m["market_p_close"] < 0.998)
          & (m["N"] >= 1) & (m["N"] <= 70) & m["actual"].notna()].copy()
    m["band35_70"] = ((m["market_p_close"] >= 0.35 - 1e-9) &
                      (m["market_p_close"] <= 0.70 + 1e-9)).astype(int)
    log(f"hist alt panel rows={len(m):,} by season/stat={m.groupby(['season_label','stat']).size().to_dict()} "
        f"band35_70={m.groupby(['season_label','stat'])['band35_70'].sum().to_dict()} "
        f"pbp_live_tov_cov={float(m['opp_pbp_live_tov_10'].notna().mean()) if 'opp_pbp_live_tov_10' in m.columns else 0:.3f}")
    return m


# ---------------------------------------------------------------------------
# MODELS (adapted from FBQ-491)
# ---------------------------------------------------------------------------
def compute_mu_base_549(df, stat, league_mean, k=3.0):
    col_prior = {"pts": "pts_10", "tpm": "tpm_10"}.get(stat, "pts_10")
    prior = pd.to_numeric(df[col_prior], errors="coerce").to_numpy(float) if col_prior in df.columns else np.full(len(df), np.nan)
    n = pd.to_numeric(df["n_prior_games"], errors="coerce").fillna(0).to_numpy(float) if "n_prior_games" in df.columns else np.zeros(len(df))
    n = np.clip(n, 0.0, 10.0)
    prior = np.where(np.isfinite(prior) & (prior > 0), prior, league_mean)
    mu = (n * prior + k * league_mean) / (n + k)
    return np.clip(mu, 0.02, 45.0)


def fit_glm_mu(X, y, offset, l2=2.0):
    y = np.asarray(y, float); offset = np.asarray(offset, float)
    p = X.shape[1]

    def obj(b):
        eta = np.clip(offset + X @ b, math.log(0.02), math.log(60.0))
        mu = np.exp(eta)
        nll = float(np.sum(mu - y * eta) + 0.5 * l2 * np.sum(b * b))
        grad = X.T @ (mu - y) + l2 * b
        return nll, grad

    res = minimize(obj, np.zeros(p), jac=True, method="L-BFGS-B",
                   options={"maxiter": 150, "ftol": 1e-9})
    return res.x.astype(float)


def fit_hgb(df, feats, market_logit):
    from sklearn.ensemble import HistGradientBoostingClassifier
    keep = []
    X = pd.DataFrame(index=df.index)
    for c in feats:
        s = pd.to_numeric(df[c], errors="coerce") if c in df.columns else pd.Series(np.nan, index=df.index)
        if s.replace([np.inf, -np.inf], np.nan).dropna().nunique() >= 2:
            keep.append(c)
            X[c] = s.to_numpy(float)
    X["market_logit"] = market_logit
    y = df["_y"].to_numpy(int) if "_y" in df.columns else df["y_yes"].to_numpy(int)
    clf = HistGradientBoostingClassifier(max_iter=100, learning_rate=0.05, max_leaf_nodes=15,
                                         min_samples_leaf=40, l2_regularization=1.0,
                                         early_stopping=False, random_state=SEED)
    clf.fit(X.to_numpy(float), y)
    return dict(clf=clf, features=keep + ["market_logit"])


def predict_hgb(fit, df, feats, market_logit):
    cols = fit.get("features", list(feats) + ["market_logit"])
    X = pd.DataFrame(index=df.index)
    for c in cols:
        if c == "market_logit":
            continue
        X[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
    X["market_logit"] = market_logit
    return np.clip(fit["clf"].predict_proba(X[cols].to_numpy(float))[:, 1], 1e-6, 1.0 - 1e-6)


def fit_models_group(train, stat, feat_groups):
    y = train["actual"].to_numpy(float)
    league_mean = float(train["actual"].mean())
    mu_base = compute_mu_base_549(train, stat, league_mean)
    ybin = (train["actual"].to_numpy(float) >= train["N"].to_numpy(int)).astype(float)
    mlog = np.asarray(logit(train["market_p_close"]), float)
    tr = train.copy(); tr["_y"] = ybin
    out = dict(stat=stat, league_mean=league_mean, feats={}, nb2={}, resid={}, hgb={})
    for grp, feats in feat_groups.items():
        feats_c = [c for c in feats if c != "min"]
        out["feats"][grp] = feats_c
        scaler = fit_feature_scaler(train, feats_c)
        X = apply_feature_scaler(train, feats_c, scaler)
        beta = fit_glm_mu(X, y, np.log(mu_base), l2=2.0)
        mu_glm = np.clip(np.exp(np.log(mu_base) + X @ beta), 0.02, 60.0)
        alpha = fit_nb2_alpha(y, mu_glm)
        out["nb2"][grp] = dict(scaler=scaler, beta=beta, alpha=alpha)
        th = fit_resid_logit(X, ybin, mlog, l2=5.0)
        out["resid"][grp] = dict(scaler=scaler, theta=th)
        out["hgb"][grp] = fit_hgb(tr, feats_c, mlog)
    return out


def predict_models_group(fit, df, stat, market_col="market_p_close", groups=None):
    mu_base = compute_mu_base_549(df, stat, fit["league_mean"])
    ybin = (df["actual"].to_numpy(float) >= df["N"].to_numpy(int)).astype(float) if "actual" in df.columns else np.zeros(len(df))
    mkt = pd.to_numeric(df[market_col], errors="coerce").to_numpy(float)
    mlog = logit(mkt)
    tmp = df.copy(); tmp["_y"] = ybin
    out = {}
    groups = groups if groups is not None else list(fit["feats"].keys())
    for grp in groups:
        if grp not in fit["feats"]:
            continue
        feats = fit["feats"][grp]
        nb = fit["nb2"][grp]
        X = apply_feature_scaler(df, feats, nb["scaler"])
        mu = np.clip(np.exp(np.log(mu_base) + X @ nb["beta"]), 0.02, 60.0)
        out[f"p_NB2_{grp}"] = nb2_sf(df["N"].to_numpy(float), mu, nb["alpha"])
        rs = fit["resid"][grp]
        Xr = apply_feature_scaler(df, feats, rs["scaler"])
        out[f"p_ResidLogit_{grp}"] = predict_resid_logit(Xr, mlog, rs["theta"])
        if grp in fit["hgb"]:
            out[f"p_HGB_{grp}"] = predict_hgb(fit["hgb"][grp], tmp, feats, mlog)
    return out


def add_delta_test(part, family, kind, stat, fold, model, metric, band, baseline,
                   delta, clusters, extra=None):
    delta = np.asarray(delta, float)
    if len(delta) < MIN_CELL_N:
        return
    for cl_name, cl_vec in clusters:
        bd = boot_delta(delta, cl_vec, seed=next_seed())
        rec = dict(
            id=f"{part}|{stat}|{fold}|{model}|{metric}|{band}|{baseline}|{cl_name}",
            part=part, family=family, kind=kind, stat=stat, fold=fold, model=model,
            metric=metric, band=band, baseline=baseline, cluster=cl_name,
            n=int(len(delta)), delta=float(np.mean(delta)), ci=bd["ci"],
            p_value=bd["p_two"], p_improve=bd["p_improve"], n_clusters=bd["n_clusters"],
            status="ok")
        if extra:
            rec.update(extra)
        TESTS.append(rec)


def run_hist_eval_549(panel):
    log("=== Historical OOS evaluation F1/F2 (alt rungs, vs B1_market_close) ===")
    summaries = []
    allf = list(dict.fromkeys([c for g in FEAT_GROUPS.values() for c in g]))
    for stat in STATS:
        sp = panel[panel["stat"] == stat].copy()
        for fold in FOLDS:
            tr = sp[sp["season_label"].isin(fold["train"])].copy()
            te = sp[sp["season_label"] == fold["test"]].copy()
            if len(tr) < 100 or len(te) < 50:
                continue
            overlap = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
            fit = fit_models_group(tr, stat, FEAT_GROUPS)
            preds = predict_models_group(fit, te, stat, market_col="market_p_close")
            for k, v in preds.items():
                te[k] = v
            y = te["y_yes"].to_numpy(float) if "y_yes" in te.columns else (te["actual"].to_numpy(float) >= te["N"].to_numpy(int)).astype(float)
            gid = te["gid"].astype(str).to_numpy()
            date = te["date_et"].astype(str).to_numpy()
            mkt = te["market_p_close"].to_numpy(float)
            bands = {"all_alt": np.ones(len(te), dtype=bool),
                     "band35_70": ((mkt >= 0.35 - 1e-9) & (mkt <= 0.70 + 1e-9))}
            for model_name in ["NB2", "ResidLogit", "HGB"]:
                for grp in ALL_GRPS:
                    pcol = f"p_{model_name}_{grp}"
                    if pcol not in te.columns:
                        continue
                    p_mod = te[pcol].to_numpy(float)
                    model = f"{model_name}_{grp}"
                    for band, mask in bands.items():
                        if int(mask.sum()) < MIN_CELL_N:
                            continue
                        cls = [("gid", gid[mask]), ("date", date[mask])]
                        for metric in ["brier", "logloss"]:
                            delta = (loss_vals(p_mod[mask], y[mask], metric)
                                     - loss_vals(mkt[mask], y[mask], metric))
                            add_delta_test("hist", f"hist_{metric}", "score", stat, fold["name"],
                                           model, metric, band, "B1_market_close", delta, cls,
                                           extra=dict(n_dates=int(len(set(date[mask]))),
                                                      n_games=int(len(set(gid[mask])))))
            m35 = bands["band35_70"]
            summ = dict(stat=stat, fold=fold["name"], n_train=int(len(tr)), n_test=int(len(te)),
                        n_35_70=int(m35.sum()), gid_overlap=int(overlap),
                        market_brier=float(np.mean((mkt - y) ** 2)),
                        market_brier_35_70=float(np.mean((mkt[m35] - y[m35]) ** 2)) if m35.sum() else None)
            for mn in ["NB2", "ResidLogit", "HGB"]:
                for grp in ALL_GRPS:
                    pc = f"p_{mn}_{grp}"
                    if pc in te.columns:
                        p = te[pc].to_numpy(float)
                        summ[f"brier_{mn}_{grp}"] = float(np.mean((p - y) ** 2))
            if "pts_sd10" in te.columns or "tpm_sd10" in te.columns:
                sdcol = "pts_sd10" if stat == "pts" else "tpm_sd10"
                if sdcol in te.columns:
                    mu_b = compute_mu_base_549(te, stat, fit["league_mean"])
                    sd_b = pd.to_numeric(te[sdcol], errors="coerce").fillna(
                        float(pd.to_numeric(tr[sdcol], errors="coerce").median())).to_numpy(float)
                    sd_b = np.clip(sd_b, 0.4, 30.0)
                    p_cont = 1.0 - norm.cdf(te["N"].to_numpy(float) - 0.5, loc=mu_b, scale=sd_b)
                    summ["brier_B1_cont"] = float(np.mean((p_cont - y) ** 2))
            summaries.append(summ)
            log(f"  {stat} {fold['name']}: train={len(tr):,} test={len(te):,} band35_70={int(m35.sum()):,} "
                f"gid_overlap={overlap} market_brier={summ['market_brier']:.4f} "
                f"Resid_full={summ.get('brier_ResidLogit_full', float('nan')):.4f} "
                f"HGB_full={summ.get('brier_HGB_full', float('nan')):.4f}")
    return summaries


def run_pbp_aux_549(panel):
    log("=== PBP aux chronological split (2025-26 H1 -> H2) ===")
    sums = []
    pbp_final = {}
    for stat in STATS:
        sp = panel[(panel["stat"] == stat) & panel["season_label"].isin(["2025-26"])].copy()
        sp = sp[sp["opp_pbp_live_tov_10"].notna()].copy() if "opp_pbp_live_tov_10" in sp.columns else sp.iloc[0:0]
        if len(sp) < 100:
            log(f"  PBP aux {stat}: insufficient rows ({len(sp)})")
            continue
        tr = sp[sp["date_et"] <= "2026-01-15"].copy()
        te = sp[sp["date_et"] > "2026-01-15"].copy()
        if len(tr) < 100 or len(te) < 50:
            continue
        feats = PBP_GROUP_FEATS
        scaler = fit_feature_scaler(tr, feats)
        Xtr = apply_feature_scaler(tr, feats, scaler)
        ytr = tr["y_yes"].to_numpy(float)
        mtr = np.asarray(logit(tr["market_p_close"]), float)
        th = fit_resid_logit(Xtr, ytr, mtr, l2=5.0)
        Xte = apply_feature_scaler(te, feats, scaler)
        mte = np.asarray(logit(te["market_p_close"]), float)
        p = predict_resid_logit(Xte, mte, th)
        te["p_PBP_ResidLogit"] = p
        # also HGB pbp
        tr_h = tr.copy(); tr_h["_y"] = tr_h["y_yes"]
        hfit = fit_hgb(tr_h, feats, mtr)
        te["p_HGB_pbp"] = predict_hgb(hfit, te, feats, mte)
        y = te["y_yes"].to_numpy(float)
        mkt = te["market_p_close"].to_numpy(float)
        gid = te["gid"].astype(str).to_numpy(); date = te["date_et"].astype(str).to_numpy()
        m35 = (mkt >= 0.35 - 1e-9) & (mkt <= 0.70 + 1e-9)
        for model_name, pcol in [("PBP_ResidLogit", "p_PBP_ResidLogit"), ("HGB_pbp", "p_HGB_pbp")]:
            pmod = te[pcol].to_numpy(float)
            for band, mask in [("all_alt", np.ones(len(te), bool)), ("band35_70", m35)]:
                if int(mask.sum()) < MIN_CELL_N:
                    continue
                cls = [("gid", gid[mask]), ("date", date[mask])]
                for metric in ["brier", "logloss"]:
                    delta = (loss_vals(pmod[mask], y[mask], metric)
                             - loss_vals(mkt[mask], y[mask], metric))
                    add_delta_test("hist", f"pbp_aux_{metric}", "score", stat, "PBP25H2",
                                   model_name, metric, band, "B1_market_close", delta, cls)
        sums.append(dict(stat=stat, n_train=int(len(tr)), n_test=int(len(te)),
                         n_test_band35_70=int(m35.sum()),
                         brier_market=float(np.mean((mkt - y) ** 2)),
                         brier_pbp=float(np.mean((p - y) ** 2)),
                         brier_market_35_70=float(np.mean((mkt[m35] - y[m35]) ** 2)) if m35.sum() else None,
                         brier_pbp_35_70=float(np.mean((p[m35] - y[m35]) ** 2)) if m35.sum() else None))
        # final PBP model on all 2025-26 PBP rows
        sp_all = sp.copy()
        scaler_f = fit_feature_scaler(sp_all, feats)
        Xf = apply_feature_scaler(sp_all, feats, scaler_f)
        th_f = fit_resid_logit(Xf, sp_all["y_yes"].to_numpy(float),
                               np.asarray(logit(sp_all["market_p_close"]), float), l2=5.0)
        pbp_final[stat] = dict(feats=feats, scaler=scaler_f, theta=th_f)
        log(f"  PBP aux {stat}: train={len(tr)} test={len(te)} "
            f"brier mkt={sums[-1]['brier_market']:.4f} pbp={sums[-1]['brier_pbp']:.4f}")
    return sums, pbp_final


# ---------------------------------------------------------------------------
# F3 FEATURES / MODELS / SCORES / TAKER ARMS
# ---------------------------------------------------------------------------
def build_f3_features_549(legs, feats):
    log("merging F3 legs with 2026-27 causal features (gid=game_id + normalized name, ET) ...")
    f26 = feats[feats["season_label"] == "2026-27"].copy()
    allf = [c for c in dict.fromkeys([x for g in FEAT_GROUPS.values() for x in g] + PBP_FEATS)
            if c != "min"]
    keep = ["gid", "nk", "pid", "date_et", "team", "opp", "posg", "dnp", "min", "played"] + \
           [c for c in allf if c in f26.columns]
    keep = list(dict.fromkeys(keep))
    f26 = f26[keep].copy()
    f26["gid"] = f26["gid"].astype(str)
    legs = legs.copy()
    legs["game_id"] = legs["game_id"].astype(str)
    m = legs.merge(f26, left_on=["game_id", "nk"], right_on=["gid", "nk"], how="left",
                   suffixes=("", "_box"))
    if "gid_box" in m.columns:
        m["box_gid"] = m["gid_box"]
        m = m.drop(columns=["gid_box"])
    else:
        m["box_gid"] = m["gid"]
    m["feat_match"] = np.where(m["pid"].notna(), "gid_name", "unmatched")
    um = m["pid"].isna()
    if um.any():
        f26b = f26.drop_duplicates(["nk", "team", "date_et"]).rename(columns={"team": "team_box"})
        fb = m.loc[um, ["nk", "team", "sd"]].merge(
            f26b, left_on=["nk", "team", "sd"], right_on=["nk", "team_box", "date_et"], how="left")
        cols_fb = [c for c in f26b.columns if c not in ("nk", "team_box", "date_et")]
        m_idx = m.index[um]
        for c in cols_fb:
            if c not in m.columns:
                m[c] = np.nan
            m.loc[m_idx, c] = fb[c].to_numpy()
        filled = m.loc[m_idx, "pid"].notna()
        m.loc[m_idx[filled.to_numpy()], "feat_match"] = "name_team_date"
    um = m["pid"].isna()
    if um.any():
        f26s = f26.sort_values("date_et")
        for idx in m.index[um]:
            nm = m.at[idx, "nk"]; sd = str(m.at[idx, "sd"])
            z = f26s[(f26s["nk"] == nm) & (f26s["date_et"] <= sd)]
            if len(z):
                zr = z.iloc[-1]
                for c in f26.columns:
                    if c not in ("nk",) and c not in m.columns:
                        m[c] = np.nan
                    if c not in ("nk", "gid") and c in zr.index:
                        m.at[idx, c] = zr[c]
                m.at[idx, "feat_match"] = "prior_snapshot"
    m["box_dnp"] = pd.to_numeric(m.get("dnp"), errors="coerce")
    m["box_min"] = pd.to_numeric(m.get("min"), errors="coerce")
    n_total = len(m)
    dnp_mask = (m["box_dnp"] == 1) | (m["box_min"] <= 0)
    unmatched = m["pid"].isna() | (m["feat_match"] == "prior_snapshot")
    m = m[~(dnp_mask | unmatched)].copy()
    m["n_excluded_dnp_unmatched"] = int(n_total - len(m))
    log(f"F3 legs total={n_total:,} kept_played={len(m):,} excluded_dnp_unmatched={n_total-len(m):,} "
        f"by_series={m.groupby('series').size().to_dict()} match={m['feat_match'].value_counts().to_dict()} "
        f"pbp_cov={float(m['opp_pbp_live_tov_10'].notna().mean()) if 'opp_pbp_live_tov_10' in m.columns else 0:.3f}")
    return m.reset_index(drop=True)


def build_f3_models_549(f3_legs, final_fits, pbp_final):
    log("scoring F3 PTS/3PM legs with final causal models ...")
    out = {}
    for stat in STATS:
        z = f3_legs[f3_legs["stat"] == stat].copy()
        if not len(z):
            out[stat] = z
            continue
        fit = final_fits.get(stat)
        if fit is None:
            out[stat] = z
            continue
        preds = predict_models_group(fit, z, stat, market_col="mid_yes", groups=ALL_GRPS)
        for k, v in preds.items():
            z[k] = v
        pf = pbp_final.get(stat)
        if pf is not None and "opp_pbp_live_tov_10" in z.columns:
            ok = z["opp_pbp_live_tov_10"].notna()
            if int(ok.sum()) >= MIN_CELL_N:
                X = apply_feature_scaler(z, pf["feats"], pf["scaler"])
                mlog = np.asarray(logit(pd.to_numeric(z["mid_yes"], errors="coerce")), float)
                p = predict_resid_logit(X, mlog, pf["theta"])
                z["p_PBP_ResidLogit"] = np.where(ok, p, np.nan)
        out[stat] = z
        log(f"  F3 scored {stat}: n={len(z):,} "
            f"brier_mid={float(np.mean((z['mid_yes'] - z['y_yes']) ** 2)):.4f} "
            f"ResidFull={float(np.mean((z['p_ResidLogit_full'] - z['y_yes']) ** 2)):.4f}")
    return out


def run_f3_scores_549(f3_all):
    log("=== F3 real-Kalshi score tests vs real mid_yes (Brier/logloss) ===")
    summaries = []
    models = [(f"{mn}_{grp}", f"p_{mn}_{grp}")
              for mn in ["NB2", "ResidLogit", "HGB"] for grp in ALL_GRPS]
    models.append(("PBP_ResidLogit", "p_PBP_ResidLogit"))
    for stat in STATS:
        z = f3_all.get(stat)
        if z is None or not len(z):
            continue
        y = z["y_yes"].to_numpy(float)
        mid = pd.to_numeric(z["mid_yes"], errors="coerce").to_numpy(float)
        gid = z["gid"].astype(str).to_numpy()
        date = z["sd"].astype(str).to_numpy()
        ya = pd.to_numeric(z["ya"], errors="coerce").to_numpy(float)
        bands = {"all_f3": np.ones(len(z), dtype=bool),
                 "band35_70": ((ya >= 0.35 - 1e-9) & (ya <= 0.70 + 1e-9))}
        for label, pcol in models:
            if pcol not in z.columns:
                continue
            p = pd.to_numeric(z[pcol], errors="coerce").to_numpy(float)
            ok = np.isfinite(p)
            for band, mask in bands.items():
                mask = mask & ok
                if int(mask.sum()) < MIN_CELL_N:
                    continue
                cls = [("gid", gid[mask]), ("date", date[mask])]
                for metric in ["brier", "logloss"]:
                    delta = loss_vals(p[mask], y[mask], metric) - loss_vals(mid[mask], y[mask], metric)
                    add_delta_test("F3", f"f3_{metric}", "score", stat, "F3", label, metric,
                                   band, "B1_market_real_mid", delta, cls,
                                   extra=dict(n_dates=int(len(set(date[mask]))),
                                              n_games=int(len(set(gid[mask])))))
        m35 = bands["band35_70"]
        summ = dict(stat=stat, n_legs=int(len(z)), n_games=int(z["gid"].nunique()),
                    n_dates=int(z["sd"].nunique()),
                    n_band35_70=int(m35.sum()), hit_rate=float(y.mean()),
                    mean_mid=float(mid.mean()), mean_ask_yes=float(ya.mean()),
                    brier_mid=float(np.mean((mid - y) ** 2)),
                    logloss_mid=float(np.mean(loss_vals(mid, y, "logloss"))),
                    brier_mid_band35_70=float(np.mean((mid[m35] - y[m35]) ** 2)) if m35.sum() else None)
        for mn in ["NB2", "ResidLogit", "HGB"]:
            pc = f"p_{mn}_full"
            if pc in z.columns:
                p = pd.to_numeric(z[pc], errors="coerce").to_numpy(float)
                summ[f"brier_{mn}_full"] = float(np.mean((p - y) ** 2))
                summ[f"brier_{mn}_full_band35_70"] = float(np.mean((p[m35] - y[m35]) ** 2)) if m35.sum() else None
        if "p_PBP_ResidLogit" in z.columns:
            p = pd.to_numeric(z["p_PBP_ResidLogit"], errors="coerce").to_numpy(float)
            p = np.where(np.isfinite(p), p, mid)
            summ["brier_PBP_ResidLogit"] = float(np.mean((p - y) ** 2))
        summaries.append(summ)
        log(f"  F3 {stat}: legs={len(z):,} dates={summ['n_dates']} band35_70={int(m35.sum()):,} "
            f"brier mid={summ['brier_mid']:.4f} NB2={summ.get('brier_NB2_full', float('nan')):.4f} "
            f"Resid={summ.get('brier_ResidLogit_full', float('nan')):.4f} "
            f"HGB={summ.get('brier_HGB_full', float('nan')):.4f} "
            f"PBP={summ.get('brier_PBP_ResidLogit', float('nan')):.4f}")
    return summaries


def _trade_cols(sub, price_arr, won_arr, model_p_arr):
    keep = ["ticker", "gid", "sd", "series", "stat", "N", "line", "mid_yes", "ya", "nb", "na", "result"]
    out = sub[[c for c in keep if c in sub.columns]].copy()
    out["side"] = "yes"
    out["price"] = np.asarray(price_arr, float)
    out["won"] = np.asarray(won_arr, bool)
    out["model_p"] = np.asarray(model_p_arr, float)
    out = out[(out["price"] > 0) & (out["price"] < 1) & out["price"].notna()].copy()
    return out.reset_index(drop=True)


def build_taker_arms_549(f3_all):
    log("=== building F3 real-ask YES taker arms (35-70c band, exact ceil fee) ===")
    frames = [z for z in f3_all.values() if z is not None and len(z)]
    if not frames:
        return []
    all_legs = pd.concat(frames, ignore_index=True)
    all_legs["ya"] = pd.to_numeric(all_legs["ya"], errors="coerce")
    all_legs["mid_yes"] = pd.to_numeric(all_legs["mid_yes"], errors="coerce")
    band = (all_legs["ya"] >= 0.35 - 1e-9) & (all_legs["ya"] <= 0.70 + 1e-9)
    all_legs["band35_70"] = band.astype(int)
    arms = []
    groups = [("ALL", all_legs)] + [(s, all_legs[all_legs["series"] == s].copy())
                                    for s in sorted(all_legs["series"].dropna().unique())]
    # pure yes bands
    for gname, gdf in groups:
        if len(gdf) < MIN_CELL_N:
            continue
        for bname, lo, hi in [("35_70", 0.35, 0.70), ("35_50", 0.35, 0.50), ("50_70", 0.50, 0.70)]:
            mk = (gdf["ya"] >= lo - 1e-9) & (gdf["ya"] <= hi + 1e-9)
            if int(mk.sum()) < MIN_CELL_N:
                continue
            sub = gdf.loc[mk].copy()
            tr = _trade_cols(sub, sub["ya"].to_numpy(float),
                             (sub["result"] == "yes").to_numpy(bool),
                             pd.to_numeric(sub["mid_yes"], errors="coerce").to_numpy(float))
            arms.append(dict(label=f"pure_yes_{bname}_{gname}", trades=tr,
                             stat="ALL" if gname == "ALL" else str(tr["stat"].iloc[0]),
                             series=gname, model="pure", kind=f"pure_yes_{bname}"))
    # model edge arms on 35-70c YES
    mod_specs = [("NB2", "full", "p_NB2_full"),
                 ("ResidLogit", "full", "p_ResidLogit_full"),
                 ("ResidLogit", "trans", "p_ResidLogit_trans"),
                 ("HGB", "full", "p_HGB_full")]
    if "p_PBP_ResidLogit" in all_legs.columns:
        mod_specs.append(("PBP", "aux", "p_PBP_ResidLogit"))
    for model, grp, pcol in mod_specs:
        if pcol not in all_legs.columns:
            continue
        for thr in [0.02, 0.05]:
            for gname, gdf in groups:
                if len(gdf) < MIN_CELL_N:
                    continue
                p = pd.to_numeric(gdf[pcol], errors="coerce").to_numpy(float)
                ok = np.isfinite(p)
                ya = gdf["ya"].to_numpy(float)
                fee = taker_fee(ya, TAKER)
                mk = ((gdf["band35_70"].to_numpy(int) == 1) & ok & (p - ya - fee > thr))
                if int(mk.sum()) < MIN_CELL_N:
                    continue
                sub = gdf.loc[mk].copy()
                tr = _trade_cols(sub, ya[mk], (sub["result"] == "yes").to_numpy(bool), p[mk])
                arms.append(dict(label=f"{model}_{grp}_edge{int(thr*100)}_{gname}", trades=tr,
                                 stat="ALL" if gname == "ALL" else str(tr["stat"].iloc[0]),
                                 series=gname, model=f"{model}_{grp}", kind=f"edge{int(thr*100)}"))
    # creative transition/fast-break filters (full ResidLogit)
    for model, pcol in [("ResidLogit", "p_ResidLogit_full"), ("PBP", "p_PBP_ResidLogit")]:
        if pcol not in all_legs.columns:
            continue
        p = pd.to_numeric(all_legs[pcol], errors="coerce").to_numpy(float)
        ya = all_legs["ya"].to_numpy(float)
        fee = taker_fee(ya, TAKER)
        base = (all_legs["band35_70"].to_numpy(int) == 1) & np.isfinite(p) & (p - ya - fee > 0.02)
        is_wing = pd.to_numeric(all_legs.get("is_wing", 0), errors="coerce").fillna(0).to_numpy(float) > 0
        fbenv = pd.to_numeric(all_legs.get("fastbreak_env_box", 0), errors="coerce").fillna(0).to_numpy(float) > 0
        pbenv = pd.to_numeric(all_legs.get("pbp_fast_env", 0), errors="coerce").fillna(0).to_numpy(float) > 0
        tasym = pd.to_numeric(all_legs.get("trans_asym_box", 0), errors="coerce").fillna(0).to_numpy(float)
        thr_t = np.nanmedian(tasym) if np.isfinite(tasym).any() else 0.0
        hi_tasym = tasym >= thr_t
        filters = {
            "creative_fastbreak_wing": base & fbenv & is_wing,
            "creative_trans_asym_hi": base & hi_tasym & is_wing,
            "creative_pbp_fastbreak": base & pbenv & is_wing,
            "creative_pbp_trans_asym": base & pbenv & (pd.to_numeric(all_legs.get("pbp_trans_asym", 0), errors="coerce").fillna(0).to_numpy(float) > 0),
        }
        for fname, mk in filters.items():
            if int(mk.sum()) < MIN_CELL_N:
                continue
            sub = all_legs.loc[mk].copy()
            tr = _trade_cols(sub, ya[mk], (sub["result"] == "yes").to_numpy(bool), p[mk])
            arms.append(dict(label=f"{model}_full_{fname}_ALL", trades=tr, stat="ALL",
                             series="ALL", model=f"{model}_full", kind=fname))
    log(f"  taker arms={len(arms)} total_trades={sum(len(a['trades']) for a in arms):,}")
    return arms


def add_taker_tests(tr, label, stat, series, family="f3_roi"):
    if tr is None or len(tr) < MIN_CELL_N:
        return []
    price = tr["price"].to_numpy(float)
    won = tr["won"].to_numpy(bool)
    fee = taker_fee(price, TAKER)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    out = []
    for cl_name, cl_col in [("gid", "gid"), ("date", "sd")]:
        br = boot_roi(profit, cost, tr[cl_col].astype(str).to_numpy(), seed=next_seed())
        rec = dict(id=f"ROI|{label}|{cl_name}", part="F3", kind="roi", family=family,
                   arm=label, stat=stat, series=series, fold="F3", liquidity="taker",
                   cluster=cl_name, side="yes", n=int(len(tr)),
                   n_games=int(tr["gid"].nunique()), n_dates=int(tr["sd"].nunique()),
                   avg_price=float(price.mean()), hit_rate=float(won.mean()),
                   roi=float(profit.sum() / cost.sum()), ci=br["ci"], p_value=br["p_two"],
                   p_pos=br["p_pos"], n_clusters=br["n_clusters"],
                   profit_sum=float(profit.sum()), cost_sum=float(cost.sum()), status="ok")
        TESTS.append(rec); out.append(rec)
    return out


# ---------------------------------------------------------------------------
# MAKER FILL-CONDITIONAL SIM (FBQ-404 simulator + shadow_sim.parquet)
# ---------------------------------------------------------------------------
def merge_maker_trades(trades, sh):
    if trades is None or len(trades) == 0 or sh is None or len(sh) == 0:
        return None
    tt = trades.copy()
    sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid",
             "L_1c", "fill_1c", "ask", "hit"]].copy()
    sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd",
                            "ask": "_sh_ask", "hit": "_sh_hit"})
    m = tt.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
    if not len(m):
        return None
    m["gid"] = m["_sh_gid"].astype(str)
    m["slate_date"] = m["_sh_sd"].astype(str)
    m["hit"] = pd.to_numeric(m["_sh_hit"], errors="coerce").fillna(0).astype(float)
    m["ask"] = pd.to_numeric(m["_sh_ask"], errors="coerce").astype(float)
    return m.reset_index(drop=True)


def run_maker_sim_549(arms):
    log("=== maker fill-conditional sim (maker_fill_simulator + shadow_sim.parquet) ===")
    if not SHADOW_SIM.exists():
        log("  shadow_sim.parquet missing; maker sim skipped")
        return dict(error="shadow_sim_missing", arms=[], n_as_tests=0, shadow_dates=[])
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), arms=[], n_as_tests=0, shadow_dates=[])
    base_pool = sh[sh["series"].isin(PROP_SERIES)
                   & (sh["ask"] >= 0.35 - 1e-9) & (sh["ask"] <= 0.90 + 1e-9)].copy()
    base_by = {"ALL": base_pool}
    for ser in PROP_SERIES:
        base_by[ser] = base_pool[base_pool["series"] == ser].copy()
    arms_out = []
    n_as = 0
    for arm in arms:
        label = arm["label"]
        tr = arm["trades"]
        m = merge_maker_trades(tr, sh)
        row = dict(label=label, model=arm["model"], kind=arm["kind"], series=arm["series"],
                   stat=arm.get("stat"), n_trades=int(len(tr)),
                   n_matched=int(len(m)) if m is not None else 0,
                   n_dates=int(m["slate_date"].nunique()) if m is not None and len(m) else 0,
                   n_games=int(m["gid"].nunique()) if m is not None and len(m) else 0)
        if m is None or len(m) < MIN_CELL_N:
            arms_out.append(row); continue
        for tag, (Lcol, Fcol) in [("bid", ("L_bid", "fill_bid")), ("bid1c", ("L_1c", "fill_1c"))]:
            st = ms.cell_stats(m, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            for cl_name, key in [("gid", "ci_gid"), ("date", "ci_date")]:
                bg = st.get(key, {}) or {}
                p_pos = bg.get("p_roi_fill_pos")
                p_two = float(min(1.0, 2.0 * p_pos)) if p_pos is not None else None
                rec = dict(id=f"MAKER|{label}|{tag}|{cl_name}", part="F3", kind="maker",
                           family="f3_maker", arm=label, model=arm["model"],
                           kind_arm=arm["kind"], stat=arm.get("stat"), series=arm["series"],
                           fold="F3", liquidity="maker", variant=tag, cluster=cl_name,
                           n=int(pt.get("n", len(m))), n_fill=int(pt.get("n_fill", 0)),
                           n_games=int(pt.get("n_games", 0) or 0), n_dates=int(pt.get("n_dates", 0) or 0),
                           fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                           y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                           roi_uncond=pt.get("roi_uncond_ceil"), roi_fill=pt.get("roi_fill_ceil"),
                           ci=bg.get("roi_fill_ceil"), p_value=p_two, p_pos=p_pos,
                           n_clusters=bg.get("n_clusters"), status="ok")
                TESTS.append(rec)
            row[f"fill_{tag}"] = pt.get("n_fill")
            row[f"fill_rate_{tag}"] = pt.get("fill_rate")
            row[f"roi_fill_{tag}"] = pt.get("roi_fill_ceil")
            row[f"y_fill_{tag}"] = pt.get("y_fill")
            row[f"y_all_{tag}"] = pt.get("y_all")
            row[f"as_{tag}"] = pt.get("adverse_vs_all")
            base = base_by.get(arm["series"], base_by["ALL"])
            if base is not None and len(base) >= 50 and len(m) >= MIN_CELL_N:
                for cl_name, ccol in [("gid", "gid"), ("date", "slate_date")]:
                    bd = boot_as_diff(m, base, Fcol, ccol, seed=next_seed())
                    if bd.get("point") is None:
                        continue
                    rec = dict(id=f"AS|{label}|{tag}|{cl_name}", part="F3", kind="as",
                               family="as_reduction", arm=label, model=arm["model"],
                               kind_arm=arm["kind"], stat=arm.get("stat"), series=arm["series"],
                               fold="F3", cluster=cl_name, variant=tag, n=int(len(m)),
                               delta=bd.get("point"), ci=bd.get("ci"), p_value=bd.get("p_two"),
                               arm_as=bd.get("arm_as"), base_as=bd.get("base_as"),
                               n_clusters=bd.get("n_clusters"), status="ok")
                    TESTS.append(rec); n_as += 1
        arms_out.append(row)
    log(f"  maker arms matched={sum(1 for a in arms_out if a['n_matched']>=MIN_CELL_N)}/{len(arms_out)} "
        f"as_tests={n_as} shadow_dates={len(sh['slate_date'].astype(str).unique())}")
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)),
                n_maker_arms_matched=int(sum(1 for a in arms_out if a["n_matched"] >= MIN_CELL_N)),
                n_as_tests=int(n_as),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil."))


# ---------------------------------------------------------------------------
# MULTIPLICITY, GATES, FROZEN EVAL, OUTPUTS
# ---------------------------------------------------------------------------
def apply_multiplicity():
    p = np.array([np.nan if t.get("p_value") is None else float(t.get("p_value")) for t in TESTS], float)
    qbh = bh_adjust(p)
    qholm = holm_adjust(p)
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


def compute_gates_549(f3_cov, maker_info):
    def sig(t):
        if not isinstance(t, dict):
            return False
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh"); d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05)

    hist_pass = [t for t in TESTS if t.get("part") in ("hist", "F3")
                 and t.get("kind") == "score" and t.get("fold") in ("F1", "F2")
                 and t.get("metric") in ("brier", "logloss")
                 and t.get("baseline", "").startswith("B1") and sig(t)]
    key = lambda t: (t.get("stat"), t.get("model"), t.get("metric"), t.get("band"), t.get("cluster"))
    f1 = {key(t): t for t in hist_pass if t.get("fold") == "F1"}
    f2 = {key(t): t for t in hist_pass if t.get("fold") == "F2"}
    matched_keys = sorted(set(f1) & set(f2))
    matched_market = [k for k in matched_keys if k[1].startswith(("NB2", "ResidLogit", "HGB"))]

    pbp_pass = [t for t in TESTS if t.get("family", "").startswith("pbp_aux")
                and t.get("fold") == "PBP25H2" and sig(t)]
    pbp_examples = [list(key(t)) for t in pbp_pass[:20]]

    as_groups = {}
    for t in TESTS:
        if t.get("family") == "as_reduction" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            as_groups.setdefault(base, {})[t.get("cluster")] = t
    as_pass_both = [b for b, d in as_groups.items()
                    if sig(d.get("gid", {})) and sig(d.get("date", {}))]

    roi_groups = {}
    for t in TESTS:
        if t.get("kind") == "roi" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            roi_groups.setdefault(base, {})[t.get("cluster")] = t
    roi_pass_both = []; roi_pass_gid_only = []; roi_pass_taker_15d = []
    for base, d in roi_groups.items():
        g = d.get("gid"); dt = d.get("date")
        def ok(t):
            if t is None:
                return False
            v = t.get("roi"); ci = t.get("ci") or [None, None]; q = t.get("q_bh")
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05 and (t.get("n") or 0) >= MIN_CELL_N)
        if ok(g) and ok(dt):
            roi_pass_both.append(base)
            if g.get("n_dates", 0) >= 15:
                roi_pass_taker_15d.append(base)
        if ok(g):
            roi_pass_gid_only.append(base)

    mk_groups = {}
    for t in TESTS:
        if t.get("kind") == "maker" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            mk_groups.setdefault(base, {})[t.get("cluster")] = t
    maker_pass_both = []
    for base, d in mk_groups.items():
        g = d.get("gid"); dt = d.get("date")
        def okm(t):
            if t is None:
                return False
            v = t.get("roi_fill"); ci = t.get("ci") or [None, None]; q = t.get("q_bh")
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05 and (t.get("n_fill") or 0) >= 20)
        if okm(g) and okm(dt):
            maker_pass_both.append(base)

    hist_matched = bool(matched_keys)
    f3_gate = bool(f3_cov.get("full_f3_coverage_gate", False))
    shadow_dates = maker_info.get("shadow_dates", []) if isinstance(maker_info, dict) else []
    maker_15d = bool(maker_pass_both) and len(shadow_dates) >= 15
    EDGE = bool(f3_gate and hist_matched and (bool(roi_pass_taker_15d) or maker_15d))
    DEPLOYABLE_FIX = bool(hist_matched or bool(as_pass_both))
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1), hist_pass_F2=bool(f2),
        hist_pass_matched=hist_matched,
        hist_pass_matched_market=bool(matched_market),
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(k) for k in matched_keys[:40]],
        pbp_aux_pass=bool(pbp_pass), n_pbp_aux_pass_tests=len(pbp_pass),
        pbp_aux_examples=pbp_examples[:15],
        adverse_sel_reduction_pass=bool(as_pass_both), n_as_pass=len(as_pass_both),
        as_pass_examples=as_pass_both[:12],
        f3_roi_pass_both=bool(roi_pass_both),
        n_f3_roi_pass_both=len(roi_pass_both),
        n_f3_roi_pass_gid_only=len(roi_pass_gid_only),
        n_f3_roi_pass_taker_15d=len(roi_pass_taker_15d),
        f3_roi_pass_taker_15d=bool(roi_pass_taker_15d),
        roi_pass_examples=roi_pass_both[:12] + roi_pass_gid_only[:12],
        f3_roi_pass_maker=bool(maker_pass_both),
        n_f3_roi_pass_maker=len(maker_pass_both),
        maker_pass_examples=maker_pass_both[:12],
        shadow_n_dates=len(shadow_dates),
        maker_min_fill=20,
        f3_full_coverage_gate=f3_gate,
        note=("EDGE = matched F1&F2 OOS Brier/logloss improvement vs B1_market_close (clustered CI, BH q<=0.05) "
              "AND positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 or fill-conditional maker ROI "
              "with shadow cache >=15 ET dates (both gid and ET-date cluster CIs >0, BH q<=0.05; maker n_fill>=20). "
              "DEPLOYABLE_FIX = matched F1&F2 OOS improvement vs B1_market_close OR fill-conditional |Delta_AS| reduction "
              "(F3, both clusters, BH q<=0.05). Beating B1_cont alone never qualifies."))


def _scrub_tmp_paths(o):
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            if k in ("preds_path", "preds", "claimed", "out_path", "out"):
                out[k] = "deleted_temp_file"
            else:
                out[k] = _scrub_tmp_paths(v)
        return out
    if isinstance(o, list):
        return [_scrub_tmp_paths(v) for v in o]
    if isinstance(o, str) and ("tmp_preds" in o or "tmp_claimed" in o or "tmp_eval" in o):
        return "deleted_temp_file"
    return o


def run_frozen_eval_549(f3_all):
    log("=== frozen_evaluator + blind_recompute on primary F3 OOS diagnostics ===")
    fsum = dict(preds_rows=0, variants={}, metadata={
        "train_seasons_F1": ["2023-24"], "test_seasons_F1": ["2024-25"],
        "train_seasons_F2": ["2023-24", "2024-25"], "test_seasons_F2": ["2025-26"],
        "f3": "Dec-2026 real Kalshi NBA PTS/3PM 35-70c YES asks; ET slate dates; Nov 28-29 excluded; DNP excluded",
        "fee_type": "taker", "fee_series": "standard",
        "p_market": "real Kalshi yes ask (F3); p_model = FBQ-549 causal transition feature model P(YES)"})
    variants = {}
    for stat in STATS:
        z = f3_all.get(stat)
        if z is None or not len(z):
            continue
        b = z[(z["ya"] >= 0.35 - 1e-9) & (z["ya"] <= 0.70 + 1e-9)].copy()
        if len(b) >= 50 and "p_ResidLogit_full" in b.columns:
            variants[f"F3_{stat}_35_70_ResidLogit_full_YES"] = b
        if len(b) >= 50 and "p_PBP_ResidLogit" in b.columns:
            variants[f"F3_{stat}_35_70_PBP_ResidLogit_YES"] = b
    frames = []
    for stat in STATS:
        z = f3_all.get(stat)
        if z is not None and len(z) and "p_ResidLogit_full" in z.columns:
            frames.append(z[(z["ya"] >= 0.35 - 1e-9) & (z["ya"] <= 0.70 + 1e-9)].copy())
    if frames:
        pcat = pd.concat(frames, ignore_index=True)
        if len(pcat) >= 50:
            variants["F3_PTS3PT_35_70_ResidLogit_full_YES"] = pcat
    blind_summary = None
    for var, z in variants.items():
        try:
            if z is None or len(z) < 50:
                continue
            pcol = "p_PBP_ResidLogit" if "PBP" in var else "p_ResidLogit_full"
            pdf = pd.DataFrame({
                "date": z["sd"].astype(str).to_numpy(),
                "outcome": z["y_yes"].to_numpy(float),
                "p_market": pd.to_numeric(z["ya"], errors="coerce").to_numpy(float),
                "p_model": pd.to_numeric(z[pcol], errors="coerce").to_numpy(float),
                "gid": z["gid"].astype(str).to_numpy(),
                "split": "f3", "fee_type": "taker", "fee_series": "standard"})
            pdf = pdf[np.isfinite(pdf["p_model"].to_numpy(float))].copy()
            fsum["preds_rows"] += int(len(pdf))
            tag = re.sub(r"[^A-Za-z0-9_]", "_", var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            outj = WORK / f"tmp_eval_{tag}.json"
            pdf.to_csv(tmp_csv, index=False)
            cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
                   "--study-id", STUDY, "--variant-id", var,
                   "--family", "fbq549_transition_fastbreak", "--status", "discard",
                   "--liquidity", "taker", "--fee-series", "standard", "--no-log",
                   "--out", str(outj)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if outj.exists():
                try:
                    fsum["variants"][var] = _scrub_tmp_paths(json.load(open(outj)))
                except Exception:
                    fsum["variants"][var] = {"error": "json_read_failed"}
            else:
                fsum["variants"][var] = {"error": (r.stderr or r.stdout)[-600:]}
            try:
                outj.unlink(); tmp_csv.unlink()
            except Exception:
                pass
        except Exception as e:
            fsum["variants"][var] = {"error": str(e)}
    try:
        best_var = None; best_n = -1
        for var, z in variants.items():
            if z is not None and len(z) > best_n:
                best_n = len(z); best_var = var
        if best_var is not None and best_n >= 50:
            sub = variants[best_var].reset_index(drop=True)
            pcol = "p_PBP_ResidLogit" if "PBP" in best_var else "p_ResidLogit_full"
            pdf = pd.DataFrame({
                "date": sub["sd"].astype(str).to_numpy(),
                "outcome": sub["y_yes"].to_numpy(float),
                "p_market": pd.to_numeric(sub["ya"], errors="coerce").to_numpy(float),
                "p_model": pd.to_numeric(sub[pcol], errors="coerce").to_numpy(float),
                "gid": sub["gid"].astype(str).to_numpy(),
                "split": "f3", "fee_type": "taker", "fee_series": "standard"})
            pdf = pdf[np.isfinite(pdf["p_model"].to_numpy(float))].copy()
            tag = re.sub(r"[^A-Za-z0-9_]", "_", best_var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            pdf.to_csv(tmp_csv, index=False)
            claimed = dict(n=int(len(pdf)),
                           brier=float((pdf["p_model"] - pdf["outcome"]).pow(2).mean()),
                           log_loss=float(-(pdf["outcome"] * np.log(np.clip(pdf["p_model"], 1e-6, 1 - 1e-6))
                                             + (1 - pdf["outcome"]) * np.log(np.clip(1 - pdf["p_model"], 1e-6, 1 - 1e-6))).mean()),
                           roi_post_fee=None)
            fv = fsum["variants"].get(best_var, {})
            mm = fv.get("metrics", fv) if isinstance(fv, dict) else {}
            try:
                if mm.get("brier") is not None:
                    claimed["brier"] = float(mm["brier"])
                if mm.get("log_loss") is not None:
                    claimed["log_loss"] = float(mm["log_loss"])
                if mm.get("roi_post_fee") is not None:
                    claimed["roi_post_fee"] = float(mm["roi_post_fee"])
            except Exception:
                pass
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                blind_summary = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "code": br.returncode}
            except Exception:
                blind_summary = {"stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "code": br.returncode}
            for pth in (cpath, tmp_csv):
                try:
                    pth.unlink()
                except Exception:
                    pass
            blind_summary = _scrub_tmp_paths(blind_summary)
            blind_summary["variant"] = best_var
    except Exception as e:
        blind_summary = {"error": str(e)}
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


def fnum(v, nd=4):
    if v is None:
        return "NA"
    try:
        x = float(v)
    except Exception:
        return str(v)
    if not math.isfinite(x):
        return "NA"
    return f"{x:.{nd}f}"


def fpct(v, nd=2):
    if v is None:
        return "NA"
    try:
        x = float(v)
    except Exception:
        return str(v)
    if not math.isfinite(x):
        return "NA"
    return f"{100.0*x:.{nd}f}%"


def md_table(headers, rows):
    L = ["| " + " | ".join(str(h) for h in headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def build_master_append(result):
    g = result["gates"]; m = result["multiplicity"]; cov = result["f3_coverage"]
    roi = result["roi_summary"]
    return [
        f"1. **FBQ-549 NBA transition/fast-break asymmetry (35-70c YES, PTS/3PM): verdict={result['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; F3 full coverage gate={g['f3_full_coverage_gate']}; "
        f"tests={m['n_tests']}, BH<=0.05={m['n_bh_0_05']}, Holm<=0.05={m['n_holm_0_05']}).",
        f"2. **Hist OOS F1/F2 vs B1_market_close (real-vig odds_hist alt consensus >=2 books):** "
        f"matched pass={g['hist_pass_matched']} (F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}); "
        f"hist pass tests={g['n_hist_pass_tests']}; PBP aux chronological pass={g['pbp_aux_pass']} ({g['n_pbp_aux_pass_tests']} tests).",
        f"3. **F3 Dec-2026 real Kalshi asks (ET slate dates, spread<=0.05, exact ceil taker fee, DNP out):** "
        f"full coverage legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']}; "
        f"settled NBA PTS/3PM legs={roi['total_target_legs']:,}; taker arms={roi['n_taker_arms']}; "
        f"ROI both-cluster pass={g['f3_roi_pass_both']} (15d={g['n_f3_roi_pass_taker_15d']}, gid-only={g['n_f3_roi_pass_gid_only']}); "
        f"maker pass={g['f3_roi_pass_maker']} ({g['n_f3_roi_pass_maker']}).",
        f"4. **Maker/AS:** maker fill-conditional sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet "
        f"(matched arms={roi['maker_matched_arms']}, shadow dates={roi['shadow_n_dates']}); |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} "
        f"(n={g['n_as_pass']}).",
        f"5. **Artifacts/guardrails:** Script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this append; "
        f"zero translated_main_fair/synthetic rows; read-only odds_hist ?mode=ro; ET slate_date joins; full 15+ date/23k+ leg F3; "
        f"temp preds deleted; no live/API/bets/git push. Next: {result['next_hypothesis'][:220]}",
    ]


def save_outputs(result):
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            r = subprocess.run(["git", "ls-files", "--error-unmatch", str(pth)],
                               cwd=str(ROOT), capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"NO-OVERWRITE GUARD: {pth} is git-tracked; aborting")
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(F.sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    r = result; g = r["gates"]; m = r["multiplicity"]; cov = r["f3_coverage"]
    L = []
    L.append("# FBQ-549: NBA Transition & Fast-Break Frequency Asymmetry — Opponent Live-Ball TOV Rate x Wing Transition Share -> PTS & 3PM YES (35-70c)")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={g['f3_full_coverage_gate']}")
    L.append(f"- **Gates detail:** hist matched={g['hist_pass_matched']} (F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}; "
             f"market baseline specs={len(g['matched_hist_specs'])}); PBP aux pass={g['pbp_aux_pass']} ({g['n_pbp_aux_pass_tests']}); "
             f"F3 taker both-cluster pass={g['f3_roi_pass_both']} (15d={g['n_f3_roi_pass_taker_15d']}, gid-only={g['n_f3_roi_pass_gid_only']}); "
             f"maker pass={g['f3_roi_pass_maker']} ({g['n_f3_roi_pass_maker']}); |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']})")
    L.append(f"- **Multiplicity:** tests={m['n_tests']} (with p={m['n_with_p']}); BH<=0.05={m['n_bh_0_05']}; Holm<=0.05={m['n_holm_0_05']}; family BH<=0.05={m['n_family_bh_0_05']}; B={r['B']} gid/ET-date clustered bootstrap")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} "
             f"({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results rows={cov['results_jsonl']['n_rows']:,}, "
             f"settled dates={cov['results_jsonl']['unique_settled_dates']}; settled NBA PTS/3PM legs={r['roi_summary']['total_target_legs']:,}; "
             f"ET slate dates, Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.")
    L.append(f"- **Guardrails:** zero translated_main_fair / synthetic fair==ask rows; historical real-vig consensus from "
             f"odds_hist multi-book >=2 devig; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` "
             f"(rows={r['roi_summary']['shadow_rows']}, dates={r['roi_summary']['shadow_n_dates']}); raw shadow_quotes.db not touched; "
             f"read-only SQLite ?mode=ro only; no live/API/secrets/bets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append("- Inputs: `fs_nba_base.parquet`, `data/nba_factors/player_features.pkl`, 2026-27 raw box JSONs "
             "(UTC->America/New_York ET slate_date), `data/odds_hist.db` (`?mode=ro`), Dec-2026 `quote_time_log` + "
             "`results.jsonl`, `data/nba_factors/summary_slim/*.json` PBP (2025-26), 2026-27 Oct-Nov stats PBP parquet, "
             "`fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap.")
    L.append(f"- Hist alt-rung panel: rows={r['hist_panel_summary']['rows']:,}; by season/stat={r['hist_panel_summary']['by_season_stat']}; "
             f"band35_70={r['hist_panel_summary']['band35_70']}; feature coverage `pts_10`={fnum(r['hist_panel_summary'].get('pts_cov'),3)}, "
             f"`tpm_10`={fnum(r['hist_panel_summary'].get('tpm_cov'),3)}.")
    L.append(f"- PBP transition audit: {json.dumps(r['pbp_audit'])}")
    L.append(f"- Real-vig odds_hist audit: {json.dumps(r['realvig_audit'])}")
    L.append(f"- F3 series coverage: {json.dumps(r['f3_series_coverage'])}")
    L.append("")
    L.append("## 2. Hypothesis & Feature Groups")
    L.append("- **Hypothesis:** opponent live-ball turnover creation (steals + bad-pass/lost-ball TOV forced) fuels transition/fast-break "
             "scoring for wings/guards (PTS) and transition trailer 3PA/3PM (3PM) more than half-court post bigs. "
             "Causal features: box-score live-ball TOV-forced proxy (opponent steals + TOV forced per 100 poss prior-10) x "
             "wing transition-scoring proxy (prior tpm36 + stl36 + pts36), plus PBP rolling prior-10 live-ball TOV forced and "
             "<=8s transition shot/3PA/3PM rates (2025-26 summary + 2026-27 Oct-Nov stats PBP).")
    L.append(f"- **Creative t2735u additions:** {r['t2735u_features']['feature_groups']['creative']}")
    L.append(f"- **PBP features:** {r['t2735u_features']['pbp_aux']}")
    L.append("- **Feature groups:** hist (prior rolling box) -> trans (+box transition asymmetry) -> full (+creative interactions); PBP aux adds rolling PBP transition rates and interactions.")
    L.append("")
    L.append("## 3. Historical OOS F1/F2 vs B1_market_close")
    if r["hist_summaries"]:
        L.append(md_table(["stat", "fold", "n_train", "n_test", "n_35-70", "gid_overlap", "mkt_Brier", "B1_cont", "ResidFull", "HGBFull", "ResidTrans"],
                          [[s["stat"], s["fold"], s["n_train"], s["n_test"], s["n_35_70"], s["gid_overlap"],
                            fnum(s.get("market_brier")), fnum(s.get("brier_B1_cont")),
                            fnum(s.get("brier_ResidLogit_full")), fnum(s.get("brier_HGB_full")),
                            fnum(s.get("brier_ResidLogit_trans"))] for s in r["hist_summaries"]]))
    else:
        L.append("- Not estimable.")
    L.append("")
    L.append("## 4. PBP Auxiliary Chronological Split (2025-26 H1 -> H2)")
    if r["pbp_summaries"]:
        L.append(md_table(["stat", "n_train", "n_test", "n_35-70", "brier_mkt", "brier_pbp", "brier_mkt_35-70", "brier_pbp_35-70"],
                          [[s["stat"], s["n_train"], s["n_test"], s["n_test_band35_70"],
                            fnum(s.get("brier_market")), fnum(s.get("brier_pbp")),
                            fnum(s.get("brier_market_35_70")), fnum(s.get("brier_pbp_35_70"))]
                           for s in r["pbp_summaries"]]))
    else:
        L.append("- Not estimable (insufficient PBP rows).")
    L.append("")
    L.append("## 5. F3 Dec-2026 Real Kalshi (PTS/3PM 35-70c YES)")
    if r["f3_summaries"]:
        L.append(md_table(["stat", "legs", "dates", "n_35-70", "mid_Brier", "ResidFull", "HGBFull", "PBP_Resid"],
                          [[s["stat"], s["n_legs"], s["n_dates"], s["n_band35_70"],
                            fnum(s.get("brier_mid")), fnum(s.get("brier_ResidLogit_full")),
                            fnum(s.get("brier_HGB_full")), fnum(s.get("brier_PBP_ResidLogit"))]
                           for s in r["f3_summaries"]]))
    roi_arms = sorted([a for a in r["roi_summary"].get("arms", []) if a.get("n", 0) >= MIN_CELL_N],
                      key=lambda a: -(a.get("roi_gid") if a.get("roi_gid") is not None else -9))[:20]
    if roi_arms:
        L.append("")
        L.append("Taker arms (top 20 by gid-clustered ROI; exact ceil fee):")
        L.append(md_table(["arm", "stat", "n", "dates", "avg_px", "hit", "ROI", "CI_gid", "CI_date", "q_BH"],
                          [[a["label"], a.get("stat"), a["n"], a.get("n_dates"), fnum(a.get("avg_price"), 3),
                            fnum(a.get("hit_rate"), 3), fpct(a.get("roi_gid"), 2),
                            f"[{fpct(a.get('ci_gid_lo'), 2)}, {fpct(a.get('ci_gid_hi'), 2)}]",
                            f"[{fpct(a.get('ci_date_lo'), 2)}, {fpct(a.get('ci_date_hi'), 2)}]",
                            fnum(a.get("q_bh"))] for a in roi_arms]))
    L.append("")
    L.append("## 6. Maker Fill-Conditional Simulation & Adverse Selection")
    mk = r.get("maker", {})
    L.append(f"- Shadow cache rows={mk.get('shadow_cache_rows')}; ET dates={mk.get('shadow_dates')} "
             f"(strict min ask <= L at bid and bid+1c; maker fee 0.0175 ceil; raw shadow_quotes.db not touched).")
    mk_arms = sorted([a for a in mk.get("arms", []) if a.get("n_matched", 0) >= MIN_CELL_N],
                     key=lambda a: -(a.get("roi_fill_bid") if a.get("roi_fill_bid") is not None else -9))[:15]
    if mk_arms:
        L.append(md_table(["arm", "n_matched", "dates", "n_fill_bid", "fill_rate", "y_fill", "AS_bid", "ROI_fill"],
                          [[a["label"], a["n_matched"], a["n_dates"], a.get("fill_bid"),
                            fnum(a.get("fill_rate_bid"), 3), fnum(a.get("y_fill_bid"), 3),
                            fnum(a.get("as_bid"), 4), fpct(a.get("roi_fill_bid"), 2)]
                           for a in mk_arms]))
    else:
        L.append("- No maker arm reached minimum matched rows.")
    L.append(f"- |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}).")
    L.append("")
    L.append("## 7. Frozen Evaluator / Blind Recompute")
    L.append(f"- Primary F3 diagnostic variants: {list(r['frozen_evaluator'].get('variants', {}).keys())}")
    L.append(f"- Pred rows evaluated={r['frozen_evaluator'].get('preds_rows')}; "
             f"blind_recompute={json.dumps(F.sanitize(r['blind_recompute']))[:600]}")
    L.append("")
    L.append("## 8. Why It Missed / Next Hypothesis")
    L.append(f"- {r['why_it_missed']}")
    L.append(f"- Next: {r['next_hypothesis']}")
    L.append("")
    L.append("## 9. Limitations")
    for x in r["limitations"]:
        L.append(f"- {x}")
    L.append("")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    log(f"wrote {OUT_MD.name}")
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        txt = re.sub(r"\n*## FBQ-549 verified summary\n.*?(?=\n## |\Z)", "", txt, flags=re.S)
        block = "\n## FBQ-549 verified summary\n" + "\n".join(build_master_append(result)) + "\n"
        MASTER.write_text(txt.rstrip() + "\n" + block, encoding="utf-8")
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append warning: {e}")


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
def main():
    log("starting FBQ-549 ...")
    f3 = F.load_f3_panel(force=False)
    odds = load_odds_alt_consensus_549()
    fs = load_fs_base_549()
    if BOX_CACHE_491.exists():
        box = pd.read_pickle(BOX_CACHE_491)
        log(f"loaded shared unified box cache rows={len(box):,}")
    else:
        box = F.load_box_all()
    feats = F.build_feature_frame(box, fs)
    pbp_pack = build_pbp_transition_roll(box)
    feats = add_transition_features_549(feats, box, pbp_pack)
    panel = build_hist_panel_549(fs, odds, feats)
    hist_sums = run_hist_eval_549(panel)
    pbp_sums, pbp_final = run_pbp_aux_549(panel)
    final_fits = {}
    for stat in STATS:
        sp = panel[panel["stat"] == stat].copy()
        final_fits[stat] = fit_models_group(sp, stat, FEAT_GROUPS)
        log(f"  final fit {stat}: n={len(sp):,} alpha_full={final_fits[stat]['nb2']['full']['alpha']:.4f}")
    f3_m = build_f3_features_549(f3["legs"], feats)
    f3_all = build_f3_models_549(f3_m, final_fits, pbp_final)
    f3_sums = run_f3_scores_549(f3_all)
    arms = build_taker_arms_549(f3_all)
    roi_arms_out = []
    for arm in arms:
        res = add_taker_tests(arm["trades"], arm["label"], arm["stat"], arm["series"])
        row = dict(label=arm["label"], stat=arm["stat"], series=arm["series"],
                   model=arm["model"], kind=arm["kind"], n=int(len(arm["trades"])),
                   n_dates=int(arm["trades"]["sd"].nunique()) if len(arm["trades"]) else 0,
                   n_games=int(arm["trades"]["gid"].nunique()) if len(arm["trades"]) else 0)
        if res:
            g = [t for t in res if t["cluster"] == "gid"][0]
            dte = [t for t in res if t["cluster"] == "date"][0]
            row.update(avg_price=g.get("avg_price"), hit_rate=g.get("hit_rate"),
                       roi_gid=g.get("roi"), ci_gid_lo=(g.get("ci") or [None, None])[0],
                       ci_gid_hi=(g.get("ci") or [None, None])[1],
                       roi_date=dte.get("roi"),
                       ci_date_lo=(dte.get("ci") or [None, None])[0],
                       ci_date_hi=(dte.get("ci") or [None, None])[1],
                       q_bh=g.get("q_bh"), p_gid=g.get("p_value"))
        roi_arms_out.append(row)
    maker = run_maker_sim_549(arms)
    mult = apply_multiplicity()
    qmap = {t.get("id"): t.get("q_bh") for t in TESTS}
    for row in roi_arms_out:
        row["q_bh"] = qmap.get(f"ROI|{row['label']}|gid")
    gates = compute_gates_549(f3["cov_full"], maker)
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    frozen, blind = run_frozen_eval_549(f3_all)
    # trim token-heavy tests list into compact JSON (keep key fields)
    tests_keep = []
    for t in TESTS:
        d = {k: v for k, v in t.items() if k not in ("profit_sum", "cost_sum")}
        tests_keep.append(d)
    roi_summary = dict(
        total_target_legs=int(sum(len(z) for z in f3_all.values() if z is not None and len(z))),
        n_taker_arms=int(len(arms)),
        maker_matched_arms=int(maker.get("n_maker_arms_matched", 0)),
        shadow_rows=int(maker.get("shadow_cache_rows", 0)),
        shadow_n_dates=int(len(maker.get("shadow_dates", []))),
        arms=roi_arms_out,
    )
    hist_panel_summary = dict(
        rows=int(len(panel)),
        by_season_stat={str(k): int(v) for k, v in panel.groupby(["season_label", "stat"]).size().items()},
        band35_70=int(panel["band35_70"].sum()),
        pts_cov=float(panel["pts_10"].notna().mean()) if "pts_10" in panel.columns else None,
        tpm_cov=float(panel["tpm_10"].notna().mean()) if "tpm_10" in panel.columns else None,
    )
    if verdict == "EDGE":
        why = "Matched F1/F2 OOS improvement vs B1_market_close and positive F3 net-of-fee ROI (or maker fill-conditional) with BH q<=0.05."
    elif verdict == "DEPLOYABLE FIX":
        why = "Beats B1_market_close OOS on F1/F2 or reduces |Delta_AS|, but no F3 ROI gate pass; not an EDGE."
    else:
        why = ("No causal transition/fast-break feature set beat B1_market_close consistently across F1 & F2 with "
               "BH q<=0.05 in both clusters, and no F3 real-ask taker/maker arm delivered positive net ROI with BH q<=0.05. "
               "Market closing prices already price team live-ball turnover pressure and wing 3PM/PTS prop levels.")
    next_h = ("Stress-test the PBP transition-window threshold (<=6/8/10s) with 2026-27 Dec play-by-play after it is captured, "
              "and test quarter-specific transition asymmetry (Q1/Q3 pace bursts) as a same-game alt-rung pricing signal; "
              "also test player-level transition 3PA share as a direct 3PM dispersion feature once full-season 2026-27 PBP exists.")
    limitations = [
        "Historical panel uses odds_hist multi-book (>=2 books) devigged closing consensus; "
        "translated_main_fair and synthetic fair==ask rows are banned and unused.",
        "PBP transition parsing covers 2025-26 summary_slim plus 2026-27 Oct-Nov stats PBP; F1/F2 main models use box-derived "
        "live-ball TOV-forced x wing transition-scoring proxy across all seasons, while PBP rolling features are tested in the "
        "2025-26 H1->H2 aux split and applied to Dec-2026 F3 using prior-only rolling.",
        "F3 settled PTS/3PM legs span 16 ET dates (>=15 gate); Dec-25 games not yet settled.",
        "Shadow maker cache fbq404_work/shadow_sim.parquet covers 9 ET dates (<15), so maker arms are diagnostic and cannot "
        "satisfy the 15+ date maker EDGE condition.",
        "2026-27 PBP stats player_id -> ESPN pid mapping uses team+surname from PBP descriptions and 2026-27 box rosters; "
        "ambiguous or unmatched non-player descriptions are skipped at player level (team level unaffected).",
        "Bootstrap uses B=2000 game- and ET-date-clustered resamples; BH and Holm multiplicity correction applied across all formal tests.",
    ]
    result = dict(
        study=STUDY,
        spec=("FBQ-549 NBA transition & fast-break frequency asymmetry: opponent live-ball turnover rate x "
              "wing transition share -> PTS & 3PM YES (35-70c)"),
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=f3["cov_full"], f3_series_coverage=f3["cov_series"],
        realvig_audit=odds["audit"], pbp_audit=pbp_pack.get("audit", {}),
        hist_panel_summary=hist_panel_summary,
        hist_summaries=hist_sums, pbp_summaries=pbp_sums, f3_summaries=f3_sums,
        t2735u_features=dict(feature_groups=FEAT_SETS, pbp_aux=PBP_FEATS),
        roi_summary=roi_summary, maker=maker, tests=tests_keep,
        frozen_evaluator=frozen, blind_recompute=blind,
        why_it_missed=why, next_hypothesis=next_h, limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1))
    save_outputs(result)
    log(f"DONE verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"elapsed={time.time() - T0:.1f}s")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq549_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


if __name__ == "__main__":
    main()
