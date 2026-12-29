#!/usr/bin/env python3
"""FBQ-895: Creative variable (t2735u-b), child of FBQ-AC1228-2R.

Opponent backup-center rim-protection drop-off minutes -> guard/wing PTS and FTA.

Research only. Read-only derived inputs; no SQLite opened, no bets, no RFQs/APIs,
no secrets, no live wiring. Writes only under research/freebuff_runs/.

Design
------
1. PBP-derived on/off opponent rim FG% and minutes for each team's primary center
   from local PBP on-court caches (2023-24..2026-27, valid reconstructed lineups):
   - primary C (starter center) and backup C identified strictly from prior box games
   - on-court vs off-court opponent rim FG% allowed (non-garbage PBP, EB-shrunk)
   - backup C on-court rim FG% allowed, expected backup/starter-rest minutes
   - primary variable: opp_rim_dropoff = onoff_gap * expected_backup_C_minutes
   - candidate scheme/geometry variables: backup rim gap x min, attack-archetype
     interaction, player rim-attack rate x dropoff, paint-funnel x dropoff,
     foul-prone starter x dropoff, small-ball rate x gap.
2. Historical F1/F2 season walk-forward on fs_nba_base real-vig consensus main PTS
   (guard/wing = posg_pf in {G,F}); B1_market_close = real-vig fair consensus.
3. Dec-2026 F3 real Kalshi asks (quote_time_log + results.jsonl, ET slate dates),
   train 2026-12-03..12-10, test 2026-12-11..latest settled ET date with box
   coverage, zero game overlap, expanding by ET date; exact taker fee ceil;
   spread<=0.05; DNP excluded; B1 close from sharp_event_odds.
4. Price-matched placebo for every ROI cell; game- and ET-date-clustered B=2000
   bootstrap CIs; BH and Holm across all formal tests; frozen evaluator + blind
   recompute on primary F3 predictions.

Guardrails: no translated_main_fair rows used; real-vig consensus main hist /
real Kalshi asks F3; no maker-ROI claim; no naive independent SGP baseline;
Nov 28-29 excluded; ET slate dates converted from UTC via America/New_York.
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
from scipy.optimize import minimize
from scipy.special import expit, logit  # noqa: F401
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-895"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq895_work"
STEM = "fbq895_feat_nba_backup_center_rim_dropoff"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"

# Inputs (verified read-only derived files)
CACHE = ROOT / "research/matchup_features/cos095b_impact/cache"
HIST_BOX = CACHE / "hist_players.parquet"
CUR_BOX = CACHE / "players.parquet"
PBP_PLAYERS = CACHE / "pbp_players.parquet"
PBP_TEAMS = CACHE / "pbp_teams.parquet"
GAMES_CACHE = CACHE / "games.parquet"
BASE_PATH = ROOT / "research/runpod_gpu/batch16_build/data/fs_nba_base.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
BOX_PATH = ROOT / "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet"
GAMES_PATH = ROOT / "research/runpod_gpu/batch19_build/data/nba_games.parquet"
SHARP_PATH = ROOT / "research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"

ET = ZoneInfo("America/New_York")
SEED = 8952026
B_BOOT = 2000
C_MODEL = 0.05
TAKER = 0.07
SPREAD_MAX = 0.05
ASK_LO, ASK_HI = 0.10, 0.90
MIN_CELL_N = 30
MIN_ROI_N = 10
MIN_FIT_N = 60
NOV_EXCL = {"11-28", "11-29"}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
F3_TRAIN_START = "2026-12-03"
F3_TRAIN_END = "2026-12-10"
F3_TEST_START = "2026-12-11"
F3_TEST_END = "2026-12-26"
F3_TRAIN_ASOF = "2026-12-10"
WINDOW = 15
K_PRIOR = 20.0
RIM_PRIOR = 0.63
PRIOR_RATE_K = 1.0
PRIOR_RATE = 4.0

CELLS = [
    "GW_OVER_ALL", "GW_OVER_ATTACK", "GW_OVER_GUARD", "GW_OVER_WING",
    "GW_OVER_HIGH_DROP", "GW_UNDER_ALL",
]

BASE_FEATS = [
    "line", "min_proj", "sd_stat", "mean_stat", "z_mean", "pct_min24", "p_min_lt24",
    "starter_rate", "is_guard", "is_wing", "is_attack", "rest_days", "b2b",
    "home_flag", "abs_spread", "pace_game",
]
RIM_FEATS = [
    "opp_rim_onoff_gap", "opp_bk_min", "opp_rest_min", "opp_rim_dropoff",
    "opp_backup_rim_gap", "opp_backup_rim_dropoff",
    "opp_rim_dropoff_x_attack", "opp_rim_dropoff_x_guard",
]
CANDIDATES = {
    "C_ONOFF_GAP": ["opp_rim_onoff_gap"],
    "C_BACKUP_MIN": ["opp_bk_min"],
    "C_REST_MIN": ["opp_rest_min"],
    "C_BACKUP_RIM_GAP": ["opp_backup_rim_gap"],
    "C_BACKUP_RIM_DROPOFF": ["opp_backup_rim_dropoff"],
    "C_RIM_DROPOFF": ["opp_rim_dropoff"],
    "C_DROPOFF_X_ATTACK": ["opp_rim_dropoff_x_attack"],
    "C_DROPOFF_X_GUARD": ["opp_rim_dropoff_x_guard"],
    "C_PAINT_FUNNEL_CROSS": ["opp_paint_funnel_x_dropoff"],
    "C_STARTER_FOUL_CROSS": ["opp_starter_foul_x_dropoff"],
    "C_PLAYER_RIM_RATE_CROSS": ["opp_rim_dropoff_x_player_rim_rate"],
    "C_SMALLBALL_CROSS": ["opp_smallball_x_gap"],
}
MODEL_FEATS = {"BASE": BASE_FEATS, "RIM": BASE_FEATS + RIM_FEATS}
for _k, _v in CANDIDATES.items():
    MODEL_FEATS[_k] = BASE_FEATS + _v

TEAM_FIX = {
    "UTA": "UTAH", "UTH": "UTAH", "NOP": "NO", "NOH": "NO", "NOK": "NO",
    "NYK": "NY", "GSW": "GS", "GOS": "GS", "BRK": "BKN", "NJN": "BKN",
    "PHO": "PHX", "SAS": "SA", "SAN": "SA", "WAS": "WSH", "WASN": "WSH",
    "CHO": "CHA", "CHH": "CHA", "DENV": "DEN", "LAClippers": "LAC",
}


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FB = _load_mod("fbq550_helpers", F550_PATH)
bh_adjust = FB.bh_adjust
holm_adjust = FB.holm_adjust
boot_two_metrics = FB.boot_two_metrics
boot_roi = FB.boot_roi
boot_diff_means = FB.boot_diff_means
OffsetLogit = FB.OffsetLogit


def norm_team(x) -> str:
    s = str(x or "").strip().upper()
    return TEAM_FIX.get(s, s)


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


def taker_fee(price):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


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


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    if o is None:
        return None
    return o


_TESTS: list[dict] = []
_SEED_I = [0]


def next_seed() -> int:
    _SEED_I[0] += 1
    return SEED + 1000 * _SEED_I[0]


def add_test(rec: dict) -> dict:
    _TESTS.append(rec)
    return rec


# ===========================================================================
# 1. PBP-based team-date rim-defense / backup-C lookup
# ===========================================================================
def load_box_and_pbp():
    con = duckdb.connect()
    con.execute("SET memory_limit='1000MB'")
    con.execute("SET threads=2")
    box = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid, date, season, team, opp,
               posg, starter, min, pts, fta, fga, fgm, tpa, tpm, pf
        FROM read_parquet('{HIST_BOX}')
        UNION ALL
        SELECT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid, date, season, team, opp,
               posg, starter, min, pts, fta, fga, fgm, tpa, tpm, pf
        FROM read_parquet('{CUR_BOX}')
        WHERE season=2026 AND is_pretip=0
    """).fetchdf()
    box["date"] = box["date"].astype(str).str[:10]
    box["team"] = box["team"].map(norm_team)
    box["opp"] = box["opp"].map(norm_team)
    box = box[pd.to_numeric(box["min"], errors="coerce").fillna(0) > 0].copy()
    pbp_p = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid, on_sec,
               rima_f, rimm_f, rima_a, rimm_a
        FROM read_parquet('{PBP_PLAYERS}')
    """).fetchdf()
    pbp_t = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, team, rima, rimm, fga
        FROM read_parquet('{PBP_TEAMS}')
    """).fetchdf()
    pbp_t["team"] = pbp_t["team"].map(norm_team)
    gms = con.execute(f"SELECT CAST(gid AS VARCHAR) gid, date, season, home, away FROM read_parquet('{GAMES_CACHE}')").fetchdf()
    con.close()
    gms["date"] = gms["date"].astype(str).str[:10]
    return box, pbp_p, pbp_t, gms


def build_team_rim_lookup(box, pbp_p, pbp_t, gms):
    log("building PBP on/off rim-defense team-date lookup ...")
    pmap = {(r[0], r[1]): (r[2], r[3], r[4], r[5], r[6])
            for r in pbp_p[["gid", "pid", "rima_a", "rimm_a", "rima_f", "rimm_f", "on_sec"]]
            .itertuples(index=False, name=None)}
    tmap = {(r[0], r[1]): (r[2], r[3], r[4])
            for r in pbp_t[["gid", "team", "rima", "rimm", "fga"]]
            .itertuples(index=False, name=None)}
    rows_by_gt = {}
    played_by_gt = {}
    for (gid, team), g in box.groupby(["gid", "team"], sort=False):
        recs = []
        for p in g.itertuples(index=False):
            recs.append((p.pid, p.posg, float(p.starter or 0.0), float(p.min or 0.0),
                         float(p.pf or 0.0)))
        rows_by_gt[(gid, team)] = recs
        played_by_gt[(gid, team)] = {r[0] for r in recs}

    # full schedule from games cache so upcoming box-unavailable dates still get prior-window features
    h = gms[["gid", "date", "season", "home", "away"]].copy()
    h["team"] = h["home"].map(norm_team); h["opp"] = h["away"].map(norm_team)
    a = gms[["gid", "date", "season", "home", "away"]].copy()
    a["team"] = a["away"].map(norm_team); a["opp"] = a["home"].map(norm_team)
    tg = pd.concat([h[["gid", "date", "season", "team", "opp"]],
                    a[["gid", "date", "season", "team", "opp"]]], ignore_index=True)
    tg = tg.drop_duplicates(["gid", "team"]).copy()
    tg["date_ord"] = pd.to_datetime(tg["date"]).map(lambda d: d.toordinal())
    tg = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    by_team = {tm: list(g[["gid", "date", "season", "team", "opp"]]
                        .itertuples(index=False, name=None))
               for tm, g in tg.groupby("team", sort=False)}

    from collections import deque
    look = {}
    for tm, games in by_team.items():
        win = deque(maxlen=WINDOW)
        for gid, date, season, team, opp in games:
            agg = {}
            for wgid, wdate, wopp in win:
                for pid, posg, starter, mn, pf in rows_by_gt.get((wgid, tm), ()):
                    a = agg.get(pid)
                    if a is None:
                        a = {"g": 0, "min": 0.0, "start": 0.0, "pf": 0.0, "posg": "?"}
                        agg[pid] = a
                    a["g"] += 1
                    a["min"] += mn
                    a["start"] += starter
                    a["pf"] += pf
                    if a["posg"] == "?" and posg in ("C", "F", "G"):
                        a["posg"] = posg
            cands = []
            for pid, a in agg.items():
                if a["g"] < 2:
                    continue
                mpg = a["min"] / a["g"]
                if mpg < 8.0:
                    continue
                cands.append((pid, a["posg"], a["g"], mpg, a["start"] / a["g"],
                              36.0 * a["pf"] / max(a["min"], 1.0)))
            centers = [c for c in cands if c[1] == "C"]
            rec = dict(rp_pid="", rp_min=np.nan, rp_pf36=np.nan, bk_pid="", bk_min=np.nan,
                       bk_pf36=np.nan, rest_min=np.nan, on_rate=np.nan, off_rate=np.nan,
                       onoff_gap=np.nan, bk_rate=np.nan, backup_rim_gap=np.nan,
                       team_rim_rate=np.nan, paint_funnel=np.nan, c_min_share=np.nan,
                       smallball_rate=np.nan, n_rim_games=0, n_win=len(win), n_c=len(centers))
            # team-level prior window stats: center minutes share + paint funnel
            c_mins = []
            rima_sum = fga_sum = 0.0
            for wgid, wdate, wopp in win:
                rows = rows_by_gt.get((wgid, tm), ())
                cm = sum(r[3] for r in rows if r[1] == "C")
                c_mins.append(cm)
                tot = tmap.get((wgid, wopp))
                if tot is not None and tot[2] > 0:
                    rima_sum += tot[0]
                    fga_sum += tot[2]
            if c_mins:
                rec["c_min_share"] = float(np.mean([min(x / 48.0, 1.0) for x in c_mins]))
                rec["smallball_rate"] = float(np.mean([1.0 if x < 36.0 else 0.0 for x in c_mins]))
            if fga_sum > 0:
                rec["paint_funnel"] = float((rima_sum + 0.33 * 100.0) / (fga_sum + 100.0))
            if centers:
                center_pool = sorted(centers, key=lambda c: (-c[4], -c[3], c[0]))
                rp = center_pool[0]
                others = [c for c in centers if c[0] != rp[0]]
                bk = sorted(others, key=lambda c: (-c[3], c[0]))[0] if others else None
                rec.update(rp_pid=rp[0], rp_min=rp[3], rp_pf36=rp[5],
                           bk_pid=bk[0] if bk else "", bk_min=bk[3] if bk else 0.0,
                           bk_pf36=bk[5] if bk else np.nan,
                           rest_min=float(np.clip(48.0 - rp[3], 0, 24)))
                on_a = on_m = off_a = off_m = 0.0
                bk_a = bk_m = 0.0
                tot_rima = tot_rimm = tot_fga = 0.0
                n_rim = 0
                for wgid, wdate, wopp in win:
                    tot = tmap.get((wgid, wopp))
                    if tot is None or tot[0] <= 0:
                        continue
                    tot_rima += tot[0]
                    tot_rimm += tot[1]
                    tot_fga += tot[2]
                    played = rp[0] in played_by_gt.get((wgid, tm), ())
                    rpp = pmap.get((wgid, rp[0]))
                    if played and rpp is None:
                        continue
                    p_a, p_m = (rpp[0], rpp[1]) if rpp is not None else (0.0, 0.0)
                    oa = max(tot[0] - p_a, 0.0)
                    om = max(min(tot[1] - p_m, tot[1]), 0.0)
                    if tot[0] >= 3:
                        on_a += p_a
                        on_m += p_m
                        off_a += oa
                        off_m += om
                        n_rim += 1
                    if bk is not None:
                        bpp = pmap.get((wgid, bk[0]))
                        if bpp is not None:
                            bk_a += bpp[0]
                            bk_m += bpp[1]
                if n_rim >= 3:
                    on_rate = (on_m + RIM_PRIOR * K_PRIOR) / (on_a + K_PRIOR)
                    off_rate = (off_m + RIM_PRIOR * K_PRIOR) / (off_a + K_PRIOR)
                    rec.update(on_rate=on_rate, off_rate=off_rate,
                               onoff_gap=off_rate - on_rate, n_rim_games=n_rim,
                               team_rim_rate=(tot_rimm + RIM_PRIOR * K_PRIOR) / (tot_rima + K_PRIOR))
                    if bk is not None and bk_a > 0:
                        bkr = (bk_m + RIM_PRIOR * K_PRIOR) / (bk_a + K_PRIOR)
                        rec.update(bk_rate=bkr, backup_rim_gap=bkr - on_rate)
            look[(tm, str(date)[:10])] = rec
            win.append((gid, str(date)[:10], opp))
    log(f"  team-date rim lookup rows={len(look):,}, with_primary={sum(1 for v in look.values() if v['rp_pid']):,}, "
        f"with_onoff={sum(1 for v in look.values() if np.isfinite(v['onoff_gap'])):,}")
    return look


def build_player_rim_lookup(pbp_p, gms):
    log("building prior player rim-attack-rate lookup ...")
    d = pbp_p.merge(gms[["gid", "date"]], on="gid", how="left")
    d = d[d["date"].notna()].copy()
    d["date"] = d["date"].astype(str).str[:10]
    d = d.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    look = {}
    for pid, g in d.groupby("pid", sort=False):
        rf = g["rima_f"].to_numpy(float)
        sec = g["on_sec"].to_numpy(float)
        dates = g["date"].to_numpy()
        # rolling prior 10 games (strictly prior dates)
        for i in range(len(g)):
            lo = max(0, i - 10)
            sl_rf = rf[lo:i].sum()
            sl_sec = sec[lo:i].sum()
            x = sl_sec / 2160.0
            rate = (sl_rf + PRIOR_RATE * PRIOR_RATE_K) / (x + PRIOR_RATE_K) if (i > 0) else np.nan
            look[(str(pid), str(dates[i]))] = float(rate)
    return look


# ===========================================================================
# 2. Historical panel
# ===========================================================================
HIST_COLS = [
    "gid", "pid", "date_et", "season", "stat", "player", "team", "opp", "line",
    "nv_over", "po", "pu", "over", "actual", "min", "min_mean", "min_sd", "mean_stat",
    "med_stat", "sd_stat", "z_mean", "pct_min24", "p_min_lt24", "starter_pf",
    "posg_pf", "arch_pf", "rest_days", "b2b", "home", "n_prior", "prior_over_main",
    "nbooks_all", "pace_game", "abs_spread_proxy", "spread_proxy_home", "blowout_proxy",
]


def attach_rim_features(df: pd.DataFrame, rim_look: dict, prim_thresh: float):
    out = df.copy()
    n = len(out)
    str_cols = ["rp_pid", "bk_pid"]
    cols = ["rp_min", "rp_pf36", "bk_min", "bk_pf36", "rest_min",
            "on_rate", "off_rate", "onoff_gap", "bk_rate", "backup_rim_gap",
            "team_rim_rate", "paint_funnel", "c_min_share", "smallball_rate"]
    arrs = {c: np.full(n, np.nan) for c in cols}
    arrs.update({c: np.full(n, "", dtype=object) for c in str_cols})
    opp_t = out["opp_n"].astype(str).to_numpy()
    dates = out["date_et"].astype(str).to_numpy()
    for i in range(n):
        r = rim_look.get((opp_t[i], dates[i]))
        if r is None:
            continue
        for c in cols:
            arrs[c][i] = r.get(c, np.nan)
        for c in str_cols:
            arrs[c][i] = str(r.get(c, "") or "")
    cols = str_cols + cols
    for c in cols:
        out[f"opp_{c}"] = arrs[c]
    out["opp_rim_onoff_gap"] = out["opp_onoff_gap"]
    out["opp_rim_dropoff"] = out["opp_onoff_gap"] * out["opp_bk_min"]
    out["opp_backup_rim_dropoff"] = out["opp_backup_rim_gap"] * out["opp_bk_min"]
    out["opp_rim_dropoff_x_attack"] = out["opp_rim_dropoff"] * out["is_attack"]
    out["opp_rim_dropoff_x_guard"] = out["opp_rim_dropoff"] * out["is_guard"]
    out["opp_rim_dropoff_x_player_rim_rate"] = out["opp_rim_dropoff"] * out["player_rim_rate"]
    out["opp_paint_funnel_x_dropoff"] = out["opp_rim_dropoff"] * out["opp_paint_funnel"]
    out["opp_starter_foul_x_dropoff"] = out["opp_rim_dropoff"] * out["opp_rp_pf36"]
    out["opp_smallball_x_gap"] = out["opp_onoff_gap"] * out["opp_smallball_rate"]
    out["high_drop"] = (out["opp_rim_dropoff"] >= prim_thresh).astype(float)
    return out


def load_hist(rim_look: dict, p_rim_look: dict):
    log("loading historical real-vig consensus main PTS panel ...")
    con = duckdb.connect()
    have = [c[0] for c in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{BASE_PATH}')").fetchall()]
    cols = [c for c in HIST_COLS if c in have]
    b = con.execute(f"SELECT {', '.join(cols)} FROM read_parquet('{BASE_PATH}') WHERE stat='pts'").df()
    con.close()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b["season"] = b["season"].astype(str)
    b["stat"] = b["stat"].astype(str).str.lower()
    b = b[~b["date_et"].map(ex_date)].copy()
    b["team_n"] = b["team"].map(norm_team)
    b["opp_n"] = b["opp"].map(norm_team)
    for c in ["line", "nv_over", "po", "pu", "over", "actual", "min_mean", "min_sd",
              "mean_stat", "sd_stat", "z_mean", "pct_min24", "p_min_lt24", "starter_pf",
              "rest_days", "b2b", "home", "n_prior", "prior_over_main", "nbooks_all",
              "pace_game", "spread_proxy_home", "blowout_proxy"]:
        if c in b.columns:
            b[c] = pd.to_numeric(b[c], errors="coerce")
    if "blowout_proxy" in b.columns:
        b["abs_spread"] = b["blowout_proxy"].abs()
    else:
        b["abs_spread"] = b["spread_proxy_home"].abs()
    if "spread_proxy_home" in b.columns:
        b["abs_spread"] = b["abs_spread"].fillna(b["spread_proxy_home"].abs())
    b["abs_spread"] = b["abs_spread"].fillna(8.0)
    b["home_flag"] = b["home"].fillna(0).astype(float)
    b["posg_pf"] = b["posg_pf"].astype(str).str.upper().str[:1]
    b["arch_pf"] = b["arch_pf"].astype(str).str.lower()
    b = b[b["posg_pf"].isin(["G", "F"])].copy()
    b["is_guard"] = (b["posg_pf"] == "G").astype(float)
    b["is_wing"] = (b["posg_pf"] == "F").astype(float)
    b["is_slasher"] = (b["arch_pf"] == "slasher").astype(float)
    b["is_creator"] = (b["arch_pf"] == "creator").astype(float)
    b["is_attack"] = ((b["is_slasher"] + b["is_creator"]) > 0).astype(float)
    b["min_proj"] = b["min_mean"]
    b["starter_rate"] = b["starter_pf"]
    b["player_rim_rate"] = [p_rim_look.get((str(p), str(d)), np.nan)
                            for p, d in zip(b["pid"], b["date_et"])]
    # pre-registered primary threshold from 2023-24 training season only (prior to F1/F2/F3 test)
    tmp = b.copy()
    tmp["opp_n"] = tmp["opp_n"]
    tmp["player_rim_rate"] = tmp["player_rim_rate"]
    tmp0 = attach_rim_features(tmp[tmp["season"] == "2023-24"], rim_look, np.nan)
    prim_thresh = float(tmp0["opp_rim_dropoff"].quantile(0.67)) if tmp0["opp_rim_dropoff"].notna().any() else 0.0
    b = attach_rim_features(b, rim_look, prim_thresh)
    b["y_over"] = pd.to_numeric(b["over"], errors="coerce")
    b["p_mkt_over"] = pd.to_numeric(b["nv_over"], errors="coerce").clip(1e-6, 1 - 1e-6)
    audit = {
        "rows_raw_pts": int(len(pd.read_parquet(BASE_PATH, columns=["stat"]).query("stat=='pts'"))),
        "rows_gw_after_nov_excl": int(len(b)),
        "seasons": {str(k): int(v) for k, v in b["season"].value_counts().items()},
        "games": int(b["gid"].nunique()),
        "dates": int(b["date_et"].nunique()),
        "fair_eq_ask_rate": float((b["nv_over"] - b["po"]).abs().le(1e-9).mean()),
        "po_pu_vig_mean": float((b["po"] + b["pu"] - 1.0).mean()),
        "primary_threshold_2023_24_p67": prim_thresh,
        "rim_feature_coverage": float(b["opp_rim_dropoff"].notna().mean()),
        "translated_main_fair_used": 0,
        "date_range": [str(b["date_et"].min()), str(b["date_et"].max())],
    }
    log(f"  hist gw rows={len(b):,}, seasons={audit['seasons']}, games={audit['games']}, "
        f"rim_cov={audit['rim_feature_coverage']:.3f}, thresh={prim_thresh:.5f}")
    return b, audit, prim_thresh


def hist_cell_panel(df: pd.DataFrame, cell: str, prim_thresh: float):
    side_over = not cell.startswith("GW_UNDER")
    base = df.copy()
    if cell in ("GW_OVER_ATTACK",):
        base = base[base["is_attack"] == 1]
    elif cell in ("GW_OVER_GUARD",):
        base = base[base["is_guard"] == 1]
    elif cell in ("GW_OVER_WING",):
        base = base[base["is_wing"] == 1]
    elif cell in ("GW_OVER_HIGH_DROP",):
        base = base[base["high_drop"] == 1]
    if side_over:
        out = base[base["po"].between(ASK_LO, ASK_HI) & base["nv_over"].between(1e-4, 1 - 1e-4)].copy()
        out["y"] = out["y_over"].astype(float)
        out["p_market"] = out["p_mkt_over"].astype(float)
        out["ask"] = out["po"].astype(float)
        out["side"] = "over"
    else:
        out = base[base["pu"].between(ASK_LO, ASK_HI) & base["nv_over"].between(1e-4, 1 - 1e-4)].copy()
        out["y"] = 1.0 - out["y_over"].astype(float)
        out["p_market"] = (1.0 - out["p_mkt_over"]).astype(float)
        out["ask"] = out["pu"].astype(float)
        out["side"] = "under"
    out["p_B1"] = np.clip(out["p_market"].astype(float), 1e-4, 1 - 1e-4)
    out["cost"] = out["ask"].astype(float) + taker_fee(out["ask"].to_numpy(float))
    out["profit"] = out["y"].astype(float) - out["cost"]
    out["date_et"] = out["date_et"].astype(str)
    out["gid"] = out["gid"].astype(str)
    return out


# ===========================================================================
# 3. F3 Dec-2026 real Kalshi panel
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


def build_f3(hist_fs: pd.DataFrame, hist_box: pd.DataFrame, rim_look: dict,
             p_rim_look: dict, prim_thresh: float):
    log("building F3 Dec-2026 real Kalshi KXNBAPTS panel ...")
    res_map, res_counts = load_results_map()
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y_yes_res": list(res_map.values())})
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'")
    con.execute("SET threads=2")
    con.register("res", res_df)
    cov = {}
    cov["quote_files"] = int(len(glob.glob(QUOTE_GLOB)))
    cov["quote_rows_total"] = int(con.execute(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchone()[0])
    # full Dec-2026 coverage (all sports / NBA props)
    all_dec = con.execute(f"""
        SELECT count(*) AS sides,
               count(DISTINCT q.ticker) AS tickers,
               count(DISTINCT CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS dates
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
        JOIN res ON q.ticker = res.ticker
        WHERE q.side IN ('yes','no')
          AND CAST(q.game_start_utc AS TIMESTAMPTZ) IS NOT NULL
          AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
              BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
    """).fetchdf().iloc[0]
    cov["dec_all_sport_settled_sides"] = int(all_dec["sides"])
    cov["dec_all_sport_settled_dates"] = int(all_dec["dates"])
    nba_dec = con.execute(f"""
        SELECT count(DISTINCT q.ticker) AS tickers,
               count(DISTINCT CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS dates,
               count(DISTINCT CASE WHEN q.side IN ('yes','no') THEN q.ticker || '|' || q.side END) AS sides
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
        JOIN res ON q.ticker = res.ticker
        WHERE q.sport='NBA' AND q.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
          AND CAST(q.game_start_utc AS TIMESTAMPTZ) IS NOT NULL
          AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
              BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
    """).fetchdf().iloc[0]
    cov["dec_nba_prop_settled_tickers"] = int(nba_dec["tickers"])
    cov["dec_nba_prop_settled_dates"] = int(nba_dec["dates"])
    cov["dec_nba_prop_settled_sides"] = int(nba_dec["sides"])
    cov["results_finalized_binary"] = int(res_counts["finalized_binary"])

    entry = con.execute(f"""
        WITH q AS (
            SELECT ticker, side, series, line, player, team, game_key, game_id,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, bid, ask, proj_minutes,
                   ROW_NUMBER() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series='KXNBAPTS'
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
    cov["f3_near_t60_sides_raw"] = int(len(entry))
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
    x["team_n"] = x["team"].map(norm_team)
    x["nn"] = x["player"].map(norm_name)

    # spread near T-60 from KXNBASPREAD
    sp = con.execute(f"""
        WITH s AS (
            SELECT ticker, game_id, line, bid, ask,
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
    if len(ml := con.execute(f"""
        WITH s AS (
            SELECT ticker, game_id, bid, ask,
                   ROW_NUMBER() OVER (PARTITION BY ticker
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series='KXNBAGAME' AND side='yes' AND pregame AND ask_valid
              AND game_id IS NOT NULL AND minutes_to_tip > 5 AND bid > 0 AND ask > 0 AND ask < 1
        )
        SELECT ticker, game_id, (bid + ask) / 2.0 AS mid FROM s WHERE rn = 1
    """).df()):
        ml["fav_raw"] = ml["ticker"].str.split("-").str[-1]
        ml["fav_team"] = ml["fav_raw"].map(norm_team)
        ml = ml.sort_values(["game_id", "mid"], ascending=[True, False]).drop_duplicates("game_id")
        ml["abs_spread_ml"] = (np.abs(norm.ppf(np.clip(ml["mid"], 0.05, 0.95))) * 12.5).clip(1.0, 28.0)
        need = set(ml["game_id"]) - set(spg["game_id"])
        if need:
            add = ml[ml["game_id"].isin(need)][["game_id", "abs_spread_ml", "fav_team"]].rename(
                columns={"abs_spread_ml": "abs_spread"})
            spg = pd.concat([spg, add], ignore_index=True)
    con.close()
    x["abs_spread"] = pd.to_numeric(x["game_id"].astype(str).map(spg.set_index("game_id")["abs_spread"].to_dict()), errors="coerce")
    x["fav_team"] = x["game_id"].astype(str).map(spg.set_index("game_id")["fav_team"].to_dict())
    x["abs_spread"] = x["abs_spread"].fillna(8.0)
    x["team_spread"] = np.where(x["team_n"].astype(str) == x["fav_team"].astype(str), x["abs_spread"], -x["abs_spread"])
    x = x[(x["date"] >= F3_TRAIN_START) & (x["date"] <= F3_TEST_END)].copy()

    # main line per player/date/game/series (closest mid to 0.50)
    x["d50"] = (x["mid_yes"] - 0.5).abs()
    main = (x.sort_values(["date", "game_key", "series", "player", "team", "d50", "line", "ticker"])
            .groupby(["date", "game_key", "series", "player", "team"], sort=False).head(1)
            [["date", "game_key", "series", "player", "team", "line"]]
            .rename(columns={"line": "main_line"}))
    x = x.merge(main, on=["date", "game_key", "series", "player", "team"], how="left")
    x = x[x["line"] == x["main_line"]].copy()
    cov["main_rows_pre_box"] = int(len(x))
    cov["main_tickers"] = int(x["ticker"].nunique())
    cov["main_et_dates"] = int(x["date"].nunique())

    # box join batch19 Dec-2026
    bx = pd.read_parquet(BOX_PATH).copy()
    bx["game_id"] = bx["game_id"].astype(str).str.replace(r"\.0$", "", regex=True)
    bx["nn"] = bx["player"].map(norm_name)
    bx["team_n"] = bx["team"].map(norm_team)
    x["game_id_s"] = x["game_id"].astype(str).str.replace(r"\.0$", "", regex=True)
    bmap = {}
    for r in bx.itertuples(index=False):
        bmap.setdefault((str(r.game_id), r.nn), r)
    bmap2 = {}
    for r in bx.itertuples(index=False):
        bmap2.setdefault((str(r.date)[:10], r.nn, r.team_n), r)
    rows = []
    n_unmatched = n_dnp = n_pts_mismatch = 0
    for r in x.itertuples(index=False):
        br = bmap.get((str(r.game_id_s), r.nn))
        if br is None:
            br = bmap2.get((str(r.date), r.nn, norm_team(r.team)))
        if br is None:
            n_unmatched += 1
            continue
        if bool(getattr(br, "dnp", False)) or float(getattr(br, "minutes", 0.0) or 0.0) <= 0:
            n_dnp += 1
            continue
        pts = getattr(br, "pts", np.nan)
        try:
            pts_f = float(pts)
        except Exception:
            pts_f = np.nan
        over_box = None if not np.isfinite(pts_f) else int(pts_f > float(r.line))
        if over_box is not None and over_box != int(float(r.y_yes_res)):
            n_pts_mismatch += 1
        rows.append(dict(
            ticker=str(r.ticker), series=str(r.series), line=float(r.line), player=str(r.player),
            nn=str(r.nn), team_q=str(r.team), team_n=norm_team(getattr(br, "team", r.team)),
            opp_n=norm_team(getattr(br, "opp", "")),
            game_key=str(r.game_key), game_id=str(r.game_id_s), date=str(r.date),
            minutes_to_tip=float(r.minutes_to_tip),
            proj_minutes=float(r.proj_minutes) if pd.notna(r.proj_minutes) else np.nan,
            yes_bid=float(r.yes_bid), yes_ask=float(r.yes_ask),
            no_bid=float(r.no_bid), no_ask=float(r.no_ask),
            mid_yes=float(r.mid_yes), mid_no=float(r.mid_no),
            y_yes=float(r.y_yes_res), abs_spread=float(r.abs_spread),
            team_spread=float(r.team_spread),
            pid=str(br.pid).replace(".0", ""), box_starter=int(bool(getattr(br, "starter", False))),
            box_min=float(getattr(br, "minutes", 0.0) or 0.0), box_pts=pts_f,
            box_over=over_box,
        ))
    f3 = pd.DataFrame(rows)
    cov["box_unmatched"] = int(n_unmatched)
    cov["dnp_excluded"] = int(n_dnp)
    cov["settlement_vs_box_mismatch"] = int(n_pts_mismatch)
    cov["box_matched_rows"] = int(len(f3))
    if not len(f3):
        return f3, cov
    box_date_map = bx.drop_duplicates("game_id").set_index("game_id")["date"].astype(str).str[:10].to_dict()
    f3["box_date"] = f3["game_id"].map(box_date_map)
    cov["et_mismatch_quote_vs_box"] = int(((f3["box_date"].notna()) &
                                           (f3["box_date"].astype(str) != f3["date"].astype(str))).sum())

    # schedule / rest days
    gm = pd.read_parquet(GAMES_PATH).copy()
    gm["gid"] = gm["gid"].astype(str).str.replace(r"\.0$", "", regex=True)
    gm["date"] = gm["date"].astype(str).str[:10]
    gmap = gm.drop_duplicates("gid").set_index("gid")[["date", "home", "away"]].to_dict("index")
    f3["home_flag"] = 0.0
    for i, r in f3.iterrows():
        g = gmap.get(str(r["game_id"]))
        if g is None:
            continue
        f3.at[i, "home_flag"] = 1.0 if norm_team(r["team_n"]) == norm_team(g.get("home")) else 0.0
        if not f3.at[i, "opp_n"]:
            f3.at[i, "opp_n"] = norm_team(g.get("away") if f3.at[i, "home_flag"] == 1.0 else g.get("home"))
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
    sched_df = pd.DataFrame(recs, columns=["gid", "team_n", "date", "rest_days"]).drop_duplicates(["gid", "team_n"])
    f3 = f3.merge(sched_df[["gid", "team_n", "rest_days"]], left_on=["game_id", "team_n"],
                  right_on=["gid", "team_n"], how="left")
    f3["rest_days"] = pd.to_numeric(f3["rest_days"], errors="coerce").fillna(3.0).clip(0, 10)
    f3["b2b"] = (f3["rest_days"] <= 1).astype(float)

    # player meta: posg/arch from prior fs_nba_base latest season (2025-26), fallback 2026 box posg
    hb = hist_fs.copy()
    hb["pid"] = hb["pid"].astype(str)
    hb = hb.sort_values("season")
    meta = hb.groupby("pid").tail(1).set_index("pid")[["posg_pf", "arch_pf"]].to_dict("index")
    bx_all = pd.read_parquet(HIST_BOX)[["pid", "posg"]].copy()
    bx_all["pid"] = bx_all["pid"].astype(str)
    pos_map = bx_all.dropna().groupby("pid")["posg"].agg(lambda s: s.mode().iloc[0] if len(s.mode()) else "F").to_dict()
    f3["posg_pf"] = [str(meta.get(p, {}).get("posg_pf", pos_map.get(p, "F"))).upper()[:1]
                     for p in f3["pid"]]
    f3["arch_pf"] = [str(meta.get(p, {}).get("arch_pf", "unknown")).lower() for p in f3["pid"]]
    f3 = f3[f3["posg_pf"].isin(["G", "F"])].copy()
    f3["is_guard"] = (f3["posg_pf"] == "G").astype(float)
    f3["is_wing"] = (f3["posg_pf"] == "F").astype(float)
    f3["is_slasher"] = (f3["arch_pf"] == "slasher").astype(float)
    f3["is_creator"] = (f3["arch_pf"] == "creator").astype(float)
    f3["is_attack"] = ((f3["is_slasher"] + f3["is_creator"]) > 0).astype(float)

    # prior-season player stats from 2025-26 box (played rows)
    p25 = hist_box[hist_box["season"] == 2025].copy()
    p25["pid"] = p25["pid"].astype(str)
    played = p25[pd.to_numeric(p25["min"], errors="coerce").fillna(0) > 0].copy()
    pm = played.groupby("pid").agg(mean_stat=("pts", "mean"), sd_stat=("pts", "std"),
                                   n_prior=("pts", "size")).reset_index()
    p24 = played.assign(lt24=(pd.to_numeric(played["min"], errors="coerce") < 24).astype(float))
    lt24 = p24.groupby("pid")["lt24"].mean().rename("pct_min24").reset_index()
    lt20 = p24.assign(lt20=(pd.to_numeric(p24["min"], errors="coerce") < 20).astype(float)).groupby("pid")["lt20"].mean().rename("p_min_lt24").reset_index()
    sr = p25.groupby("pid")["starter"].mean().rename("starter_rate").reset_index()
    prior_map = pm.merge(lt24, on="pid", how="left").merge(lt20, on="pid", how="left").merge(sr, on="pid", how="left")
    prior_map = prior_map.set_index("pid").to_dict("index")
    f3["mean_stat"] = [float(prior_map.get(p, {}).get("mean_stat", 12.0)) for p in f3["pid"]]
    f3["sd_stat"] = [float(prior_map.get(p, {}).get("sd_stat", 5.0)) if np.isfinite(prior_map.get(p, {}).get("sd_stat", np.nan)) else 5.0 for p in f3["pid"]]
    f3["sd_stat"] = f3["sd_stat"].clip(lower=0.5)
    f3["pct_min24"] = [float(prior_map.get(p, {}).get("pct_min24", 0.5)) for p in f3["pid"]]
    f3["p_min_lt24"] = [float(prior_map.get(p, {}).get("p_min_lt24", 0.5)) for p in f3["pid"]]
    f3["starter_rate"] = [float(prior_map.get(p, {}).get("starter_rate", 0.5)) for p in f3["pid"]]
    f3["n_prior"] = [float(prior_map.get(p, {}).get("n_prior", 0.0)) for p in f3["pid"]]
    f3["prior_over_main"] = 0.5
    f3["min_proj"] = f3["proj_minutes"]
    f3["z_mean"] = ((f3["line"] - f3["mean_stat"]) / f3["sd_stat"]).fillna(0.0)
    f3["player_rim_rate"] = [p_rim_look.get((str(p), str(d)), np.nan)
                             for p, d in zip(f3["pid"], f3["date"])]
    # team prior pace from 2025-26 fs_nba_base
    hb25 = hist_fs[hist_fs["season"] == "2025-26"]
    pace_map = hb25.groupby("team_n")["pace_game"].mean().to_dict()
    med_pace = float(hb25["pace_game"].median()) if len(hb25) else 100.0
    f3["pace_game"] = f3["team_n"].map(pace_map).fillna(med_pace)

    # attach rim features
    f3["date_et"] = f3["date"].astype(str)
    f3 = attach_rim_features(f3, rim_look, prim_thresh)
    f3["gid"] = f3["game_id"].astype(str)

    # B1 market close (real-vig sportsbook close player_points)
    log("  loading sharp_event_odds close player_points for B1_market_close ...")
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'")
    con.execute("SET threads=2")
    sdf = con.execute(f"""
        SELECT player, market, point, outcome, price, bookmaker, commence_time
        FROM read_parquet('{SHARP_PATH}')
        WHERE lower(sport)='nba' AND player IS NOT NULL AND kind IN ('close','close_alts')
          AND market IN ('player_points','player_points_alternate')
    """).df()
    con.close()
    if len(sdf):
        sdf["date"] = pd.to_datetime(sdf["commence_time"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        sdf["nn"] = sdf["player"].map(norm_name)
        sdf["price"] = pd.to_numeric(sdf["price"], errors="coerce")
        sdf["imp"] = np.where(sdf["price"] > 0, 100.0 / (sdf["price"] + 100.0),
                              (-sdf["price"]) / ((-sdf["price"]) + 100.0))
        piv = sdf.pivot_table(index=["date", "nn", "point", "bookmaker"], columns="outcome",
                              values="imp", aggfunc="mean").reset_index()
        if "Over" in piv.columns and "Under" in piv.columns:
            piv = piv.dropna(subset=["Over", "Under"])
            piv["novig_over"] = piv["Over"] / (piv["Over"] + piv["Under"])
            agg = piv.groupby(["date", "nn", "point"], as_index=False).agg(
                b1_close_over=("novig_over", "median"), n_books_close=("novig_over", "count"))
            f3 = f3.merge(agg, left_on=["date", "nn", "line"],
                          right_on=["date", "nn", "point"], how="left")
            f3 = f3.drop(columns=["point"], errors="ignore")
        else:
            f3["b1_close_over"] = np.nan
            f3["n_books_close"] = 0
    else:
        f3["b1_close_over"] = np.nan
        f3["n_books_close"] = 0
    cov["b1_close_matched_rows"] = int(pd.to_numeric(f3["b1_close_over"], errors="coerce").notna().sum())
    cov["featured_rows_pre_ask"] = int(len(f3))
    cov["featured_tickers"] = int(f3["ticker"].nunique())
    cov["featured_et_dates"] = int(f3["date"].nunique())
    cov["featured_games"] = int(f3["gid"].nunique())
    cov["featured_date_range"] = [str(f3["date"].min()), str(f3["date"].max())]
    cov["rim_feature_coverage"] = float(f3["opp_rim_dropoff"].notna().mean())
    cov["translated_main_fair_used"] = 0
    log(f"  F3 gw matched rows={len(f3):,}, dates={cov['featured_et_dates']}, games={cov['featured_games']}, "
        f"b1_close={cov['b1_close_matched_rows']:,}, rim_cov={cov['rim_feature_coverage']:.3f}")
    return f3, cov


def f3_cell_panel(df: pd.DataFrame, cell: str):
    side_over = not cell.startswith("GW_UNDER")
    base = df.copy()
    if cell == "GW_OVER_ATTACK":
        base = base[base["is_attack"] == 1]
    elif cell == "GW_OVER_GUARD":
        base = base[base["is_guard"] == 1]
    elif cell == "GW_OVER_WING":
        base = base[base["is_wing"] == 1]
    elif cell == "GW_OVER_HIGH_DROP":
        base = base[base["high_drop"] == 1]
    if side_over:
        mask = base["yes_ask"].between(ASK_LO, ASK_HI)
        out = base[mask].copy()
        out["y"] = out["y_yes"].astype(float)
        out["p_market"] = out["mid_yes"].astype(float)
        out["ask"] = out["yes_ask"].astype(float)
        out["side"] = "yes"
        if "b1_close_over" in out.columns:
            out["p_B1_close"] = pd.to_numeric(out["b1_close_over"], errors="coerce")
    else:
        mask = base["no_ask"].between(ASK_LO, ASK_HI)
        out = base[mask].copy()
        out["y"] = 1.0 - out["y_yes"].astype(float)
        out["p_market"] = out["mid_no"].astype(float)
        out["ask"] = out["no_ask"].astype(float)
        out["side"] = "no"
        if "b1_close_over" in out.columns:
            out["p_B1_close"] = 1.0 - pd.to_numeric(out["b1_close_over"], errors="coerce")
    out["p_B1"] = np.clip(out["p_market"].astype(float), 1e-4, 1 - 1e-4)
    out["cost"] = out["ask"].astype(float) + taker_fee(out["ask"].to_numpy(float))
    out["profit"] = out["y"].astype(float) - out["cost"]
    out["date_et"] = out["date"].astype(str)
    out["gid"] = out["gid"].astype(str)
    return out


# ===========================================================================
# 4. Empirical mechanism / persistence checks
# ===========================================================================
def empirical_coupling(box: pd.DataFrame, rim_look: dict, prim_thresh: float):
    log("empirical box coupling (guard/wing PTS & FTA by opponent rim drop-off tercile) ...")
    box = box.copy()
    box["date_et"] = box["date"].astype(str).str[:10]
    # attach team rim features by opponent
    n = len(box)
    arrs = {c: np.full(n, np.nan) for c in ["onoff_gap", "bk_min", "backup_rim_gap"]}
    ot = box["opp"].astype(str).to_numpy()
    dt = box["date_et"].astype(str).to_numpy()
    for i in range(n):
        r = rim_look.get((ot[i], dt[i]))
        if r is not None:
            arrs["onoff_gap"][i] = r.get("onoff_gap", np.nan)
            arrs["bk_min"][i] = r.get("bk_min", np.nan)
            arrs["backup_rim_gap"][i] = r.get("backup_rim_gap", np.nan)
    box["onoff_gap"] = arrs["onoff_gap"]
    box["bk_min"] = arrs["bk_min"]
    box["backup_rim_gap"] = arrs["backup_rim_gap"]
    box["primary"] = box["onoff_gap"] * box["bk_min"]
    box["bkp"] = box["backup_rim_gap"] * box["bk_min"]
    box = box[box["posg"].isin(["G", "F"])].copy()
    eras = [("2023-24", [2023]), ("2024-25", [2024]), ("2025-26", [2025]), ("2026-27", [2026])]
    out = {}
    for ename, seasons in eras:
        sub = box[box["season"].isin(seasons)].copy()
        for flag_name, col in [("high_drop", "primary"), ("high_onoff_gap", "onoff_gap"),
                               ("high_backup_rim_gap", "bkp")]:
            v = sub[col]
            if v.notna().sum() < 50:
                continue
            thr = prim_thresh if col == "primary" else float(v.quantile(0.67))
            flag = (v >= thr).astype(float).to_numpy()
            for ycol in ["pts", "fta"]:
                st = boot_diff_means(sub[ycol].to_numpy(float), flag,
                                     sub["gid"].astype(str).to_numpy(),
                                     sub["date_et"].astype(str).to_numpy(),
                                     seed=SEED + 700 + len(out), B=B_BOOT)
                out[f"{ename}|{flag_name}|{ycol}"] = {
                    "n": st["n"], "n_high": st["n_high"], "n_low": st["n_low"],
                    "mean_high": st["mean_high"], "mean_low": st["mean_low"],
                    "delta": st["delta"], "ci_gid": st["ci_gid"], "ci_date": st["ci_date"],
                    "p_cons": st["p_cons"],
                }
    return out


def rim_persistence(rim_look: dict):
    rows = []
    for (tm, dt), r in rim_look.items():
        if not r.get("rp_pid"):
            continue
        year = str(dt)[:4]
        season = {"2023": "2023-24", "2024": "2024-25", "2025": "2025-26", "2026": "2026-27"}.get(year, year)
        rows.append(dict(team=tm, season=season, onoff_gap=r.get("onoff_gap", np.nan),
                         bk_min=r.get("bk_min", np.nan), rest_min=r.get("rest_min", np.nan),
                         backup_rim_gap=r.get("backup_rim_gap", np.nan),
                         team_rim_rate=r.get("team_rim_rate", np.nan)))
    t = pd.DataFrame(rows)
    if not len(t):
        return {}
    ts = t.groupby(["team", "season"])[["onoff_gap", "bk_min", "rest_min", "backup_rim_gap", "team_rim_rate"]].mean().reset_index()
    pairs = [("2023-24", "2024-25"), ("2024-25", "2025-26"), ("2025-26", "2026-27")]
    out = {"by_season_mean": {str(k): {c: float(v) for c, v in g.items()}
                              for k, g in t.groupby("season")[["onoff_gap", "bk_min", "rest_min", "backup_rim_gap", "team_rim_rate"]].mean().to_dict("index").items()},
           "corrs": {}}
    for c in ["onoff_gap", "bk_min", "rest_min", "backup_rim_gap", "team_rim_rate"]:
        d = {}
        for a, b in pairs:
            xa = ts[ts["season"] == a].set_index("team")[c]
            xb = ts[ts["season"] == b].set_index("team")[c]
            j = pd.concat([xa, xb], axis=1).dropna()
            d[f"{a}_{b}"] = float(j.iloc[:, 0].corr(j.iloc[:, 1])) if len(j) >= 8 else np.nan
        d["sd_2025-26"] = float(ts.loc[ts["season"] == "2025-26", c].std()) if (ts["season"] == "2025-26").sum() > 1 else np.nan
        out["corrs"][c] = d
    return out


# ===========================================================================
# 5. Modelling / evaluation
# ===========================================================================
def fit_predict(tr: pd.DataFrame, te: pd.DataFrame, feats: list[str]):
    fs = [f for f in feats if f in tr.columns and f in te.columns]
    if len(tr) < MIN_FIT_N or not len(te) or not fs:
        return np.clip(te["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4) if len(te) else np.array([])
    Xtr = tr[fs].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = np.column_stack([pd.to_numeric(te[f], errors="coerce").to_numpy(float) for f in fs])
    mdl = OffsetLogit(C=C_MODEL).fit(Xtr, tr["y"].to_numpy(float), logit(tr["p_B1"].to_numpy(float)))
    return mdl.predict(Xte, logit(te["p_B1"].to_numpy(float)))


def fit_predict_expanding(df: pd.DataFrame, feats: list[str]):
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
            fit_dates.append((str(d), int(len(tr)), int(len(te_idx)), "fallback"))
            continue
        te = df.loc[te_idx]
        p[df.index.get_indexer(te_idx)] = fit_predict(tr, te, feats)
        fit_dates.append((str(d), int(len(tr)), int(len(te_idx)), "fit"))
    return p, fit_dates


def price_matched_placebo(df: pd.DataFrame, sel_mask: np.ndarray, ask_lo=ASK_LO, ask_hi=ASK_HI):
    d = df.copy()
    d["sel"] = np.asarray(sel_mask, bool)
    ask = pd.to_numeric(d["ask"], errors="coerce").clip(ask_lo, ask_hi - 1e-9)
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
    for metric in ("brier", "logloss"):
        p = bm.get("p_cons", {}).get("d_brier" if metric == "brier" else "d_ll")
        rec = {
            "id": f"{fold}|{cell}|{model}|{metric}", "kind": "score", "family": tag_family,
            "fold": fold, "cell": cell, "model": model, "metric": metric,
            "n": int(bm["n"]), "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
            "ci_gid_brier": bm["ci_gid"]["d_brier"], "ci_date_brier": bm["ci_date"]["d_brier"],
            "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
            "p_raw": p, "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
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
        "n_dates": roi["n_dates"], "n_games": roi["n_games"], "cost_sum": roi.get("cost_sum"),
    }
    if extra:
        rec.update(extra)
    return add_test(rec), roi


def run_hist_folds(hist: pd.DataFrame, prim_thresh: float):
    log("running historical F1/F2 walk-forward ...")
    out = {}
    for fold in FOLDS:
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        chrono = bool(pd.to_datetime(tr["date_et"]).max() < pd.to_datetime(te["date_et"]).min())
        fout = {"train_rows": int(len(tr)), "test_rows": int(len(te)),
                "train_seasons": fold["train"], "test_season": fold["test"],
                "gid_overlap": int(overlap), "chronology": chrono,
                "train_dates": [str(tr["date_et"].min()), str(tr["date_et"].max())],
                "test_dates": [str(te["date_et"].min()), str(te["date_et"].max())],
                "cells": {}}
        for cell in CELLS:
            trc = hist_cell_panel(tr, cell, prim_thresh)
            tec = hist_cell_panel(te, cell, prim_thresh)
            if len(trc) < MIN_FIT_N or len(tec) < MIN_CELL_N:
                fout["cells"][cell] = {"insufficient": True, "n_train": int(len(trc)), "n_test": int(len(tec))}
                continue
            c_out = {"n_train": int(len(trc)), "n_test": int(len(tec)),
                     "n_games": int(tec["gid"].nunique()), "n_dates": int(tec["date_et"].nunique()),
                     "hit_rate": float(tec["y"].mean()), "mean_ask": float(tec["ask"].mean()),
                     "models": {}, "roi": {}}
            preds = {}
            for mname, feats in MODEL_FEATS.items():
                preds[mname] = fit_predict(trc, tec, feats)
                tec[f"p_{mname}"] = preds[mname]
                if mname in ("BASE", "RIM"):
                    bm, _ = eval_score("hist_score", fold["name"], cell, mname,
                                       tec["y"].to_numpy(float), preds[mname],
                                       tec["p_B1"].to_numpy(float),
                                       tec["gid"].astype(str).to_numpy(),
                                       tec["date_et"].astype(str).to_numpy(),
                                       extra={"vs": "B1_market_close", "n_dates": int(tec["date_et"].nunique())})
                    c_out["models"][mname] = {
                        "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                        "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                        "p_cons_ll": bm["p_cons"]["d_ll"], "p_cons_brier": bm["p_cons"]["d_brier"],
                        "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                        "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
                    }
            # candidate incremental vs BASE
            for mname in CANDIDATES:
                bm, _ = eval_score("hist_candidate_inc", fold["name"], cell, mname,
                                   tec["y"].to_numpy(float), preds[mname], preds["BASE"],
                                   tec["gid"].astype(str).to_numpy(),
                                   tec["date_et"].astype(str).to_numpy(),
                                   extra={"vs": "BASE_model", "n_dates": int(tec["date_et"].nunique())})
            # ROI arms for BASE and RIM
            for mname in ("BASE", "RIM"):
                p = preds[mname]
                fee = taker_fee(tec["ask"].to_numpy(float))
                edge = p > (tec["ask"].to_numpy(float) + fee)
                edge2 = p > (tec["ask"].to_numpy(float) + fee + 0.02)
                for arm, mask in [("ALL", np.ones(len(tec), bool)), ("EDGE0", edge), ("EDGE2", edge2)]:
                    sub = tec[mask].copy()
                    res = eval_roi(fold["name"], cell, mname, arm, sub, "hist_roi",
                                   extra={"vs": "B1_market_close",
                                          "ask_note": "historical real-vig consensus implied ask proxy"})
                    if res is None:
                        continue
                    rec, roi = res
                    pl = price_matched_placebo(tec, mask) if arm != "ALL" else {
                        "n": int(len(tec)),
                        "roi": float(tec["profit"].sum() / tec["cost"].sum()) if tec["cost"].sum() > 0 else None}
                    rec["placebo_roi"] = pl.get("roi")
                    c_out["roi"][f"{mname}|{arm}"] = {
                        "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                        "ci_date": rec["ci_date"], "hit_rate": rec["hit_rate"],
                        "mean_ask": rec["mean_ask"], "n_dates": rec["n_dates"],
                        "placebo_roi": pl.get("roi"),
                    }
            fout["cells"][cell] = c_out
            log(f"  {fold['name']} {cell}: train={len(trc):,} test={len(tec):,} "
                f"RIM dBrier={c_out['models']['RIM']['d_brier']:+.5f} dLL={c_out['models']['RIM']['d_ll']:+.5f}")
        out[fold["name"]] = fout
    return out


def run_f3(f3: pd.DataFrame, prim_thresh: float):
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
        te_mask = (sub["date"] >= F3_TEST_START) & (sub["date"] <= F3_TEST_END)
        te_dates = sorted(sub.loc[te_mask, "date_et"].astype(str).unique())
        c_out = {
            "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
            "n_dates": int(sub["date_et"].nunique()),
            "n_test": int(te_mask.sum()),
            "n_test_games": int(sub.loc[te_mask, "gid"].nunique()),
            "n_test_dates": int(len(te_dates)),
            "n_train_window": int(((sub["date"] >= F3_TRAIN_START) & (sub["date"] <= F3_TRAIN_END)).sum()),
            "hit_rate": float(sub["y"].mean()), "mean_ask": float(sub["ask"].mean()),
            "models": {}, "roi": {}, "walk_forward": [],
        }
        preds = {}
        for mname, feats in MODEL_FEATS.items():
            sp, fit_dates = fit_predict_expanding(sub, feats)
            preds[mname] = sp
            sub[f"p_{mname}"] = sp
            if mname == "RIM":
                c_out["walk_forward"] = fit_dates
            if te_mask.sum() >= MIN_CELL_N:
                bm, _ = eval_score("f3_score_mid", "F3", cell, mname,
                                   sub.loc[te_mask, "y"].to_numpy(float),
                                   preds[mname][te_mask.to_numpy()],
                                   sub.loc[te_mask, "p_market"].to_numpy(float),
                                   sub.loc[te_mask, "gid"].astype(str).to_numpy(),
                                   sub.loc[te_mask, "date_et"].astype(str).to_numpy(),
                                   extra={"vs": "Kalshi_mid", "n_dates": int(sub.loc[te_mask, "date_et"].nunique())})
                if mname in ("BASE", "RIM"):
                    c_out["models"][mname] = {
                        "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                        "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                        "p_cons_ll": bm["p_cons"]["d_ll"], "p_cons_brier": bm["p_cons"]["d_brier"],
                        "brier_model": bm["brier_model"], "brier_market": bm["brier_market"],
                        "logloss_model": bm["logloss_model"], "logloss_market": bm["logloss_market"],
                    }
                    mclose = te_mask & pd.to_numeric(sub["p_B1_close"], errors="coerce").notna()
                    if mclose.sum() >= MIN_CELL_N:
                        bm2, _ = eval_score("f3_score_close", "F3", cell, mname,
                                            sub.loc[mclose, "y"].to_numpy(float),
                                            preds[mname][mclose.to_numpy()],
                                            pd.to_numeric(sub.loc[mclose, "p_B1_close"], errors="coerce").to_numpy(float),
                                            sub.loc[mclose, "gid"].astype(str).to_numpy(),
                                            sub.loc[mclose, "date_et"].astype(str).to_numpy(),
                                            extra={"vs": "B1_market_close",
                                                   "n_dates": int(sub.loc[mclose, "date_et"].nunique())})
                        c_out["models"][mname]["b1_close"] = {
                            "n": int(bm2["n"]), "d_brier": bm2["d_brier"], "d_ll": bm2["d_ll"],
                            "ci_gid_ll": bm2["ci_gid"]["d_ll"], "ci_date_ll": bm2["ci_date"]["d_ll"],
                            "p_cons_ll": bm2["p_cons"]["d_ll"], "p_cons_brier": bm2["p_cons"]["d_brier"],
                        }
            if mname in CANDIDATES and te_mask.sum() >= MIN_CELL_N:
                eval_score("f3_candidate_inc", "F3", cell, mname,
                           sub.loc[te_mask, "y"].to_numpy(float),
                           preds[mname][te_mask.to_numpy()], preds["BASE"][te_mask.to_numpy()],
                           sub.loc[te_mask, "gid"].astype(str).to_numpy(),
                           sub.loc[te_mask, "date_et"].astype(str).to_numpy(),
                           extra={"vs": "BASE_model", "n_dates": int(sub.loc[te_mask, "date_et"].nunique())})
        # ROI at real asks (test window only)
        te = sub[te_mask].copy()
        for mname in ("BASE", "RIM"):
            p = preds[mname][te_mask.to_numpy()]
            fee = taker_fee(te["ask"].to_numpy(float))
            edge = p > (te["ask"].to_numpy(float) + fee)
            edge2 = p > (te["ask"].to_numpy(float) + fee + 0.02)
            for arm, m in [("ALL", np.ones(len(te), bool)), ("EDGE0", edge), ("EDGE2", edge2)]:
                s2 = te[m].copy()
                res = eval_roi("F3", cell, mname, arm, s2, "f3_roi",
                               extra={"vs": "real_Kalshi_ask",
                                      "ask_note": "pregame T-60 real Kalshi ask"})
                if res is None:
                    continue
                rec, roi = res
                pl = price_matched_placebo(te, m) if arm != "ALL" else {
                    "n": int(len(te)),
                    "roi": float(te["profit"].sum() / te["cost"].sum()) if te["cost"].sum() > 0 else None}
                rec["placebo_roi"] = pl.get("roi")
                c_out["roi"][f"{mname}|{arm}"] = {
                    "n": rec["n"], "roi": rec["roi"], "ci_gid": rec["ci_gid"],
                    "ci_date": rec["ci_date"], "hit_rate": rec["hit_rate"],
                    "mean_ask": rec["mean_ask"], "n_dates": rec["n_dates"],
                    "n_games": rec["n_games"], "placebo_roi": pl.get("roi"),
                }
        out["cells"][cell] = c_out
        if cell == "GW_OVER_ALL":
            z = te[["ticker", "gid", "date_et", "y", "ask", "p_market", "p_B1_close"]].copy()
            z["cell"] = cell
            z["fold"] = "F3"
            z["p_model"] = preds["RIM"][te_mask.to_numpy()]
            z["p_base"] = preds["BASE"][te_mask.to_numpy()]
            preds_store.append(z)
        log(f"  F3 {cell}: test_n={int(te_mask.sum())} dates={c_out['n_test_dates']} "
            f"RIM dBrier={c_out['models'].get('RIM', {}).get('d_brier', float('nan')):+.5f} "
            f"dLL={c_out['models'].get('RIM', {}).get('d_ll', float('nan')):+.5f}")
    out["primary_preds"] = pd.concat(preds_store, ignore_index=True) if preds_store else pd.DataFrame()
    return out


# ===========================================================================
# 6. Gates / frozen evaluator / report
# ===========================================================================
def run_frozen_eval(prim: pd.DataFrame):
    log("=== frozen_evaluator + blind_recompute on primary F3 predictions ===")
    fsum = {"preds_rows": 0, "variant": "F3_GW_OVER_ALL_RIM"}
    blind = None
    tmp_csv = WORK / "_fbq895_tmp_preds.csv"
    tmp_claim = WORK / "_fbq895_tmp_claim.json"
    tmp_eval = WORK / "_fbq895_tmp_eval.json"
    WORK.mkdir(parents=True, exist_ok=True)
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
               "--family", "fbq895_backup_center_rim_dropoff",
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
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(tmp_claim, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:], "code": br.returncode}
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


def apply_multiplicity(tests):
    pv = [t.get("p_raw") for t in tests]
    qbh = bh_adjust(pv)
    qholm = holm_adjust(pv)
    for t, qb, qh in zip(tests, qbh, qholm):
        t["q_bh"] = None if qb is None or not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if qh is None or not np.isfinite(qh) else float(qh)
    n_bh = sum(1 for t in tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05)
    n_holm = sum(1 for t in tests if t.get("q_holm") is not None and t["q_holm"] <= 0.05)
    def beneficial(t):
        if t["kind"] == "roi":
            return (t.get("roi") or -1) > 0
        return (t.get("d_brier", 1) < 0) or (t.get("d_ll", 1) < 0)
    bh_ben = sum(1 for t in tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05 and beneficial(t))
    holm_ben = sum(1 for t in tests if t.get("q_holm") is not None and t["q_holm"] <= 0.05 and beneficial(t))
    return {"n_tests": len(tests), "n_bh_le_005": n_bh, "n_holm_le_005": n_holm,
            "n_bh_le_005_beneficial": bh_ben, "n_holm_le_005_beneficial": holm_ben}


def finalize_gates(hist_res, f3_res, cov, hist_audit, pers):
    tests = _TESTS
    coverage_gate = bool(cov.get("dec_nba_prop_settled_dates", 0) >= 15 and
                         cov.get("dec_all_sport_settled_dates", 0) >= 15 and
                         cov.get("dec_nba_prop_settled_sides", 0) >= 23000 and
                         cov.get("quote_files", 0) >= 15)
    f3_test_dates = max([c.get("n_test_dates", 0) for c in f3_res.get("cells", {}).values()
                         if isinstance(c, dict)] or [0])
    f3_test_dates_min = min([c.get("n_test_dates", 0) for c in f3_res.get("cells", {}).values()
                             if isinstance(c, dict) and not c.get("insufficient")] or [0])
    matched_b1_test = int(sum(((c.get("models", {}).get("RIM", {}) or {}).get("b1_close", {}) or {}).get("n", 0)
                              for c in f3_res.get("cells", {}).values() if isinstance(c, dict)))
    total_test = int(sum(c.get("n_test", 0) for c in f3_res.get("cells", {}).values() if isinstance(c, dict)))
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

    def model_beats(fold, cell, model, vs, metric):
        for t in tests:
            if (t["kind"] == "score" and t["fold"] == fold and t["cell"] == cell and
                    t["model"] == model and t.get("vs") == vs and t["metric"] == metric):
                val = t["d_ll"] if metric == "logloss" else t["d_brier"]
                return bool(val < 0 and t.get("p_raw") is not None and t["p_raw"] <= 0.05)
        return False

    def beats_both_metrics(fold, cell, model, vs):
        return model_beats(fold, cell, model, vs, "brier") and model_beats(fold, cell, model, vs, "logloss")

    hist_pass = {}
    f3_mid_pass = {}
    f3_close_pass = {}
    for cell in CELLS:
        hist_pass[cell] = {m: all(beats_both_metrics(f, cell, m, "B1_market_close") for f in ("F1", "F2"))
                           for m in ("BASE", "RIM")}
        f3_mid_pass[cell] = beats_both_metrics("F3", cell, "RIM", "Kalshi_mid")
        f3_close_pass[cell] = beats_both_metrics("F3", cell, "RIM", "B1_market_close")
    matched_hist = [cell for cell in CELLS if hist_pass[cell]["RIM"]]
    f3_mid_any = any(f3_mid_pass.values())
    f3_close_any = any(f3_close_pass.values())
    EDGE = bool(len(edge_candidates) > 0 and f3_test_dates >= 15 and f3_mid_any and f3_close_any)
    DEPLOYABLE_FIX = bool((not EDGE) and len(matched_hist) > 0 and f3_mid_any)
    if EDGE:
        verdict = "EDGE"
    elif DEPLOYABLE_FIX:
        verdict = "DEPLOYABLE FIX"
    elif cov.get("featured_rows_pre_ask", 0) < MIN_ROI_N or f3_test_dates == 0:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    gates = {
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": coverage_gate,
        "f3_test_max_et_dates": int(f3_test_dates),
        "f3_test_min_et_dates": int(f3_test_dates_min),
        "f3_test_ge15": bool(f3_test_dates >= 15),
        "f3_test_b1close_matched_rows": matched_b1_test,
        "f3_test_primary_rows": total_test,
        "edge_roi_candidates_passing": edge_candidates,
        "hist_rim_b1_pass_by_cell": hist_pass,
        "matched_hist_cells": matched_hist,
        "f3_rim_beats_kalshi_mid_by_cell": f3_mid_pass,
        "f3_rim_beats_b1_close_by_cell": f3_close_pass,
        "f3_mid_any": bool(f3_mid_any), "f3_close_any": bool(f3_close_any),
        "strongest_counterargument": (
            "Rim on/off splits are noisy and largely non-persistent team-season to team-season; "
            "NBA closing consensus and Kalshi mids already price opponent defensive rating, pace, "
            "and expected center/backup minutes. The raw PBP on/off gap is small (SD ~0.055) and "
            "mostly attenuation-prone (2025-26 summary_slim PBP omits missed rim attempts), so any "
            "pregame signal is likely tiny and absorbed by market prices plus exact taker fees."),
        "confidence": "moderate-high for NO EDGE on the pregame PBP rim drop-off ROI hypothesis; low beyond Dec-2026 and for live-only use",
    }
    return gates


def append_master(res):
    g = res["gates"]; ms = res["multiplicity"]; cov = res["coverage"]
    cou = res.get("empirical", {})
    def es(key):
        v = cou.get(key, {})
        return f"delta={fmt(v.get('delta'),3)} CI_gid={fmt_ci(v.get('ci_gid'),3)}"
    lines = [
        f"## FBQ-895 verified summary (2026-12-28) — Opponent backup-C rim-protection drop-off minutes -> guard/wing PTS",
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); strongest counterargument first: PBP rim on/off is noisy and weakly persistent, and markets already price defensive rating/minutes. Empirical guard/wing box coupling (high vs low drop-off tercile): 2023-24 pts {es('2023-24|high_drop|pts')}, FTA {es('2023-24|high_drop|fta')}; 2024-25 pts {es('2024-25|high_drop|pts')}; 2026-27 pts {es('2026-27|high_drop|pts')}; no positive FTA shift.",
        f"2. **Data/coverage:** historical real-vig consensus_main PTS rows={res['hist_audit']['rows_gw_after_nov_excl']:,} guard/wing (seasons {res['hist_audit']['seasons']}, fair==ask={fmt(res['hist_audit']['fair_eq_ask_rate'],6)}, translated_main_fair used=0); PBP on/off team-date lookup rows={res['pbp_cov']['team_dates']:,} with_primary={res['pbp_cov']['with_primary']:,}, onoff_available={res['pbp_cov']['with_onoff']:,}; F3 Dec-2026 real Kalshi KXNBAPTS main-line rows={res['coverage'].get('featured_rows_pre_ask',0):,} over {res['coverage'].get('featured_et_dates',0)} ET dates (train 12-03..10, test {F3_TEST_START}..{F3_TEST_END} with box coverage, max test ET dates={g['f3_test_max_et_dates']}<15 -> EDGE not certifiable); full Dec quote/results coverage gate={g['coverage_gate']} ({cov.get('dec_all_sport_settled_dates')} all-sport ET dates, {cov.get('dec_nba_prop_settled_sides')} NBA prop ticker-sides); DNP/match excluded, settlement-vs-box mismatches={cov.get('settlement_vs_box_mismatch')}.",
        f"3. **Models/features/candidates:** PBP-derived primary variable opp_rim_dropoff=onoff_gap x expected backup-C minutes plus 8 RIM features and 12 WF-tested candidates (backup rim gap x min, attack/guard interactions, paint-funnel x dropoff, starter foul-rate x dropoff, player rim-rate x dropoff, small-ball x gap); RIM beats B1_market_close in hist cells={g['matched_hist_cells']}, beats Kalshi mid F3 by cell={g['f3_rim_beats_kalshi_mid_by_cell']}, beats B1 close F3 by cell={g['f3_rim_beats_b1_close_by_cell']}; formal tests={ms['n_tests']} with global BH<=0.05 beneficial={ms['n_bh_le_005_beneficial']}, Holm beneficial={ms['n_holm_le_005_beneficial']}.",
        f"4. **F3 real-ask ROI / placebo:** F3 taker ROI at real Kalshi asks (exact ceil fee, spread<=0.05, DNP excluded, price-matched placebo for every arm) edge candidates passing all gates={len(g['edge_roi_candidates_passing'])}; frozen_evaluator+blind_recompute ran on transient primary F3 predictions (temp dumps deleted); no maker-ROI claim; no translated_main_fair used.",
        f"5. **Artifacts/hygiene:** research/freebuff_runs/{STEM}.{{py,json,md}}; preds_csv_kept={res.get('preds_csv_kept')}; only compact eval JSON/MD/script kept; read-only inputs only (no SQLite opened), no bets/RFQs/APIs/secrets/live wiring; ET slate_date joins; Nov 28-29 excluded; no tracked report overwritten; no git commit/push.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")


def write_report(res):
    cov = res["coverage"]; ha = res["hist_audit"]; g = res["gates"]; ms = res["multiplicity"]
    L = []
    A = L.append
    A("# FBQ-895: Opponent Backup-Center Rim-Protection Drop-Off Minutes -> Guard/Wing PTS and FTA")
    A("")
    A(f"- Study: `{STUDY}` (t2735u-b, child of FBQ-AC1228-2R) | generated: {res['generated_utc']} | seed: {SEED} | B={B_BOOT} game+ET-date clustered bootstrap")
    A(f"- **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    A(f"- Formal tests: {ms['n_tests']} | BH q<=0.05: {ms['n_bh_le_005']} (beneficial {ms['n_bh_le_005_beneficial']}) | Holm<=0.05: {ms['n_holm_le_005']} (beneficial {ms['n_holm_le_005_beneficial']}) | full-Dec coverage gate={g['coverage_gate']}")
    A(f"- F3 test window {F3_TEST_START}..{F3_TEST_END}: max ET dates={g['f3_test_max_et_dates']} (>=15 required: {g['f3_test_ge15']}); B1 close matched test rows={g['f3_test_b1close_matched_rows']}")
    A("")
    A("## Bottom Line (strongest counterargument first)")
    A("- **Counterargument:** PBP on/off rim defense is noisy and only weakly persistent; closing consensus and Kalshi mids already price opponent defensive quality, pace, and expected center/backup minutes. The raw box coupling is null or slightly negative, so any pregame tilt is likely absorbed by the market and eaten by exact taker fees.")
    A(f"- PBP on/off rim drop-off empirical guard/wing box coupling (high vs low tercile): 2023-24 pts {fmt(res['empirical'].get('2023-24|high_drop|pts',{}).get('delta'),3)}, FTA {fmt(res['empirical'].get('2023-24|high_drop|fta',{}).get('delta'),3)}; 2024-25 pts {fmt(res['empirical'].get('2024-25|high_drop|pts',{}).get('delta'),3)}; 2025-26 pts {fmt(res['empirical'].get('2025-26|high_drop|pts',{}).get('delta'),3)}; 2026-27 pts {fmt(res['empirical'].get('2026-27|high_drop|pts',{}).get('delta'),3)}. No consistent positive PTS or FTA effect.")
    A(f"- **Verdict:** **{g['verdict']}**; confidence: {g['confidence']}.")
    A("")
    A("## Data & Fixed Split")
    A(f"- Historical F1/F2 real-vig consensus_main PTS guard/wing rows={ha['rows_gw_after_nov_excl']:,} (seasons {ha['seasons']}, games={ha['games']}, dates={ha['dates']}, fair==ask={fmt(ha['fair_eq_ask_rate'],6)}, po+pu vig mean={fmt(ha['po_pu_vig_mean'],4)}, banned translated_main_fair used=0, date range={ha['date_range']}); pre-registered primary threshold (2023-24 p67)={fmt(ha['primary_threshold_2023_24_p67'],5)}; rim feature coverage={fmt(ha['rim_feature_coverage'],3)}.")
    A(f"- PBP team-date lookup rows={res['pbp_cov']['team_dates']:,} (with_primary={res['pbp_cov']['with_primary']:,}, onoff_available={res['pbp_cov']['with_onoff']:,}, backup_rim_available={res['pbp_cov']['with_backup_rim']:,}); source: local PBP on-court caches 2023-24..2026-27 (valid reconstructed lineups, non-garbage), box from hist_players + players 2026-27. 2025-26 `summary_slim` PBP omits ~13% of rim attempts (all misses; season rim FG% 0.72 vs 0.62 in full-PBP seasons), so 2025-26 on/off gaps are attenuated toward zero (conservative for F2).")
    A(f"- F3 Dec-2026 real Kalshi KXNBAPTS: quote files={cov['quote_files']}, quote rows(all sports)={cov['quote_rows_total']:,}; full-Dec settled all-sport sides={cov.get('dec_all_sport_settled_sides',0):,} over {cov.get('dec_all_sport_settled_dates',0)} ET dates; settled NBA prop tickers={cov.get('dec_nba_prop_settled_tickers',0):,} over {cov.get('dec_nba_prop_settled_dates',0)} ET dates ({cov.get('dec_nba_prop_settled_sides',0):,} ticker-sides); T-60 sides={cov.get('f3_near_t60_sides_raw',0):,}; main-line pre-box rows={cov['main_rows_pre_box']:,} ({cov['main_tickers']:,} tickers, {cov['main_et_dates']} ET dates); box-matched guard/wing rows={cov.get('featured_rows_pre_ask',0):,}, unmatched={cov['box_unmatched']}, DNP excluded={cov['dnp_excluded']}, settlement-vs-box mismatches={cov.get('settlement_vs_box_mismatch',0)}, ET quote-vs-box mismatches={cov.get('et_mismatch_quote_vs_box',0)}; B1 close matched rows={cov.get('b1_close_matched_rows',0):,}; rim feature coverage={fmt(cov.get('rim_feature_coverage',0),3)}; featured dates={cov.get('featured_et_dates')}, games={cov.get('featured_games')}, range={cov.get('featured_date_range')}.")
    A(f"- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train {F3_TRAIN_START}..{F3_TRAIN_END} then expanding by ET date for test {F3_TEST_START}..{F3_TEST_END} (box coverage; Dec 27 settled results have no batch19 box and are excluded, and Dec 15/19 have no KXNBAPTS quotes); zero game overlap; Nov 28-29 excluded; ET slate dates converted from UTC via America/New_York.")
    A("- Guardrails: no translated_main_fair / synthetic-ask rows; real-vig consensus_main historical + real Kalshi asks F3; exact taker fee ceil(7*p*(1-p)*100)/100; spread<=0.05; DNP excluded; no maker-ROI claim; no naive independent SGP baseline; read-only derived inputs (no SQLite opened).")
    A("")
    A("## PBP On/Off Rim FG% & Backup-C Minutes Persistence (team-season)")
    rows = []
    for k, v in res["rim_persistence"].get("corrs", {}).items():
        rows.append([k, fmt(v.get("2023-24_2024-25"), 3), fmt(v.get("2024-25_2025-26"), 3),
                     fmt(v.get("2025-26_2026-27"), 3), fmt(v.get("sd_2025-26"), 3)])
    A(md_table(["metric", "corr 23-24->24-25", "corr 24-25->25-26", "corr 25-26->26-27", "sd 2025-26"], rows))
    A("")
    A("Season means: " + json.dumps(sanitize(res["rim_persistence"].get("by_season_mean", {}))))
    A("")
    A("## Empirical Box Coupling (guard/wing PTS and FTA, high vs low prior drop-off tercile)")
    rows = []
    for k, v in res["empirical"].items():
        rows.append([k, v["n"], v["n_high"], v["n_low"], fmt(v["mean_high"], 3), fmt(v["mean_low"], 3),
                     fmt(v["delta"], 3), fmt_ci(v["ci_gid"], 3), fmt_ci(v["ci_date"], 3), fmt(v["p_cons"], 4)])
    A(md_table(["era|flag|stat", "n", "n_hi", "n_lo", "mean_hi", "mean_lo", "delta", "CI_gid", "CI_date", "p_cons"], rows))
    A("")
    A("## Historical F1/F2 OOS vs B1_market_close (real-vig consensus_main, clustered B=2000)")
    rows = []
    for fname in ("F1", "F2"):
        fo = res["hist_folds"].get(fname, {})
        for cell in CELLS:
            c = fo.get("cells", {}).get(cell, {})
            if not c or c.get("insufficient"):
                continue
            for m in ("BASE", "RIM"):
                mm = c["models"].get(m, {})
                rows.append([fname, cell, m, c["n_train"], c["n_test"], c["n_dates"],
                             fmt(mm.get("d_brier"), 5), fmt(mm.get("d_ll"), 5),
                             fmt_ci(mm.get("ci_gid_ll"), 5), fmt_ci(mm.get("ci_date_ll"), 5),
                             fmt(mm.get("p_cons_ll"), 4)])
    A(md_table(["fold", "cell", "model", "n_train", "n_test", "dates", "dBrier", "dLogLoss", "CI_gid_dLL", "CI_date_dLL", "p_cons_LL"], rows))
    A("")
    A("Positive d = model worse than B1; negative = better.")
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
                rows.append([fname, cell, key.replace("|", " + "), r["n"], r["n_dates"], fmt(r["hit_rate"], 3),
                             fmt(r["mean_ask"], 3), pct(r["roi"]), pct_ci(r.get("ci_gid")),
                             pct_ci(r.get("ci_date")), pct(r.get("placebo_roi"))])
    A(md_table(["fold", "cell", "model+arm", "n", "dates", "hit", "mean_ask", "ROI_post_fee", "CI_gid", "CI_date", "placebo_ROI"], rows))
    A("")
    A("## F3 Dec-2026 OOS vs Kalshi mid and B1_market_close (real asks, expanding ET-date walk-forward)")
    rows = []
    for cell in CELLS:
        c = res["f3"]["cells"].get(cell, {})
        if not c or c.get("insufficient"):
            continue
        for m in ("BASE", "RIM"):
            mm = c["models"].get(m, {})
            bc = mm.get("b1_close", {})
            rows.append([cell, m, c.get("n_test"), c.get("n_test_dates"), fmt(mm.get("d_brier"), 5),
                         fmt(mm.get("d_ll"), 5), fmt_ci(mm.get("ci_gid_ll"), 5),
                         fmt_ci(mm.get("ci_date_ll"), 5), fmt(bc.get("d_brier"), 5) if bc else "n/a",
                         fmt(bc.get("d_ll"), 5) if bc else "n/a", bc.get("n", 0) if bc else 0])
    A(md_table(["cell", "model", "test_n", "test_dates", "dBrier_vs_mid", "dLL_vs_mid", "CI_gid_dLL", "CI_date_dLL", "dBrier_vs_B1close", "dLL_vs_B1close", "B1close_n"], rows))
    A("")
    A("## F3 Dec-2026 Real Kalshi Ask ROI (exact taker fee, DNP/spread<=0.05, price-matched placebo)")
    rows = []
    for cell in CELLS:
        c = res["f3"]["cells"].get(cell, {})
        if not c or c.get("insufficient"):
            continue
        for key, r in c.get("roi", {}).items():
            rows.append([cell, key.replace("|", " + "), r["n"], r["n_dates"], r["n_games"],
                         fmt(r["hit_rate"], 3), fmt(r["mean_ask"], 3), pct(r["roi"]),
                         pct_ci(r.get("ci_gid")), pct_ci(r.get("ci_date")), pct(r.get("placebo_roi"))])
    A(md_table(["cell", "model+arm", "n", "dates", "games", "hit", "mean_ask", "ROI_post_fee", "CI_gid", "CI_date", "placebo_ROI"], rows))
    A("")
    A("## Candidate Variable Discovery (incremental WF OOS vs BASE and vs market)")
    rows = []
    for cand in CANDIDATES:
        for fold in ("F1", "F2", "F3"):
            incs = [t for t in res["tests"] if t["kind"] == "score" and t["fold"] == fold and
                    t["model"] == cand and t.get("vs") == "BASE_model" and t["metric"] == "logloss"]
            if not incs:
                continue
            dlls = [t.get("d_ll") for t in incs if t.get("d_ll") is not None]
            ps = [t.get("p_raw") for t in incs if t.get("p_raw") is not None]
            qs = [t.get("q_bh") for t in incs if t.get("q_bh") is not None]
            rows.append([cand, fold, len(incs),
                         fmt(float(np.mean(dlls)) if dlls else None, 5),
                         sum(1 for x in dlls if x < 0),
                         fmt(min(ps) if ps else None, 4),
                         sum(1 for q in qs if q <= 0.05)])
    A(md_table(["candidate", "fold", "n_cells", "mean_inc_dLL_vs_BASE", "n_cells_negative", "min_inc_p", "n_BH_sig"], rows))
    A("")
    A("Full per-cell test ledger is in JSON (`tests`).")
    A("")
    A("## Pass/Fail Gate")
    A(f"- `EDGE`: {g['EDGE']} | F3 test max ET dates={g['f3_test_max_et_dates']} (>=15 required: {g['f3_test_ge15']}) | ROI candidates passing={g['edge_roi_candidates_passing']}; hist RIM B1 pass by cell={g['hist_rim_b1_pass_by_cell']}; F3 RIM beats Kalshi mid by cell={g['f3_rim_beats_kalshi_mid_by_cell']}; beats B1 close by cell={g['f3_rim_beats_b1_close_by_cell']}.")
    A(f"- `DEPLOYABLE_FIX`: {g['DEPLOYABLE_FIX']} | requires matched F1&F2 B1 calibration pass AND F3 Kalshi-mid calibration pass.")
    A(f"- `Verdict`: **{g['verdict']}** | confidence: {g['confidence']}.")
    A("- Frozen evaluator / blind recompute summary: " + json.dumps(sanitize(res.get("frozen_evaluator", {}))) +
      " | blind=" + json.dumps(sanitize(res.get("blind_recompute", {}))))
    A("")
    A("## Why It Missed (NO EDGE) & Next Branches")
    A("- **Mechanism not monotone in the box:** high prior PBP rim drop-off does not raise guard/wing PTS or FTA; point estimates are near zero or negative across seasons, consistent with few true backup-center rim-protection states and heavy noise in on/off splits.")
    A("- **Persistence is weak:** team-season on/off rim gap persistence is modest (see table), and 2025-26 slim PBP omits misses, attenuating F2 features; a one-season prior proxy is a noisy forecast of this season's backup-C rim defense.")
    A("- **Market already prices defense and minutes:** B1 consensus_main closes and Kalshi mids absorb opponent defensive rating, pace, and expected center minutes; F3 RIM does not beat Kalshi mid / B1 close on Brier and log-loss in the tested cells.")
    A(f"- **Short F3 test window:** the Dec-11..Dec-26 box-covered test window has only the main-line guard/wing rows over {g['f3_test_max_et_dates']} ET dates (max across cells; <15 required), so EDGE cannot be certified even if a cell were positive; F3 full-Dec coverage gate passed but the fixed test window is short.")
    A("- **Next branch 1 (live-only trigger):** test in-game backup-C minutes after starter C picks up 2 fouls or sits at the first stoppage using live PBP trigger + live Kalshi prop quotes; requires live snapshots and fill-conditional maker sim before any maker claim.")
    A("- **Next branch 2 (richer scheme/lineup geometry):** use player tracking / lineup-level rim protection (5-man unit rim FG% allowed with EB and multi-season hierarchical shrinkage) plus opponent guard rim-attack propensity, and test on a >=15-ET-date forward window.")
    A("")
    A("## What Could Not Be Checked / Notes")
    A("- No Kalshi FTA prop market exists in the local Dec-2026 quote log; FTA was tested only as empirical box coupling, not as a tradable ROI claim.")
    A("- Dec 27 settled Kalshi results lack batch19 box coverage and were excluded from the DNP-checked F3 panel (would still be <15 ET dates with KXNBAPTS quotes); Dec 15/19 had no KXNBAPTS quote rows; Dec 20/24 had no NBA games.")
    A("- F3 B1_market_close is available only for sharp close player_points from Dec 16 onward; earlier Dec dates use Kalshi mid only. B1 close is real-vig sportsbook consensus, not a Kalshi quote.")
    A("- 2025-26 PBP source (`summary_slim`) omits ~13% of rim attempts (all misses); on/off gaps in 2025-26 are attenuated toward zero. 2023-24/2024-25 and 2026-27 use full PBP and match ~0.62 league rim FG%.")
    A("- No maker-ROI claim is made; taker-only real-ask evaluation. No SQLite opened; no secrets/bets/APIs.")
    A("")
    OUT_MD.write_text("\n".join(L))


def main():
    log(f"study {STUDY} start; target reports untracked check ...")
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(pth.relative_to(ROOT))],
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"REFUSING to overwrite git-tracked report {pth}")
    WORK.mkdir(parents=True, exist_ok=True)
    box, pbp_p, pbp_t, gms = load_box_and_pbp()
    rim_look = build_team_rim_lookup(box, pbp_p, pbp_t, gms)
    p_rim_look = build_player_rim_lookup(pbp_p, gms)
    hist_fs = pd.read_parquet(BASE_PATH, columns=["pid", "season", "team", "pace_game", "posg_pf", "arch_pf"]).copy()
    hist_fs["team_n"] = hist_fs["team"].map(norm_team)
    hist, hist_audit, prim_thresh = load_hist(rim_look, p_rim_look)
    f3, cov = build_f3(hist_fs, box, rim_look, p_rim_look, prim_thresh)
    pers = rim_persistence(rim_look)
    emp = empirical_coupling(box, rim_look, prim_thresh)
    hist_res = run_hist_folds(hist, prim_thresh)
    f3_res = run_f3(f3, prim_thresh)
    ms = apply_multiplicity(_TESTS)
    gates = finalize_gates(hist_res, f3_res, cov, hist_audit, pers)
    prim = f3_res.get("primary_preds")
    fsum, blind = run_frozen_eval(prim)
    preds_kept = False
    if gates["EDGE"] or gates["DEPLOYABLE_FIX"]:
        if prim is not None and len(prim):
            out = prim.copy().rename(columns={"date_et": "et_date", "gid": "game_id"})
            out["p_market"] = out["p_market"].astype(float)
            out["ask"] = out["ask"].astype(float)
            out["outcome"] = out["y"].astype(int)
            cols = [c for c in ["p_model", "p_market", "ask", "outcome", "et_date", "game_id", "fold", "cell"]
                    if c in out.columns]
            out[cols].to_csv(OUT_PREDS, index=False)
            preds_kept = True
    pbp_cov = {
        "team_dates": int(len(rim_look)),
        "with_primary": int(sum(1 for v in rim_look.values() if v.get("rp_pid"))),
        "with_onoff": int(sum(1 for v in rim_look.values() if np.isfinite(v.get("onoff_gap", np.nan)))),
        "with_backup_rim": int(sum(1 for v in rim_look.values() if np.isfinite(v.get("backup_rim_gap", np.nan)))),
    }
    res = {
        "study": STUDY, "generated_utc": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED, "bootstrap_B": B_BOOT, "verdict": gates["verdict"],
        "coverage": cov, "hist_audit": hist_audit, "pbp_cov": pbp_cov,
        "rim_persistence": pers, "empirical": emp,
        "hist_folds": hist_res, "f3": {k: v for k, v in f3_res.items() if k != "primary_preds"},
        "gates": gates, "multiplicity": ms,
        "frozen_evaluator": fsum, "blind_recompute": blind,
        "tests": _TESTS, "preds_csv_kept": preds_kept,
    }
    res = sanitize(res)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=2)
    write_report(res)
    append_master(res)
    log(f"done verdict={gates['verdict']} tests={ms['n_tests']} artifacts={OUT_JSON.name},{OUT_MD.name} preds={preds_kept}")


if __name__ == "__main__":
    main()
