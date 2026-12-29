#!/usr/bin/env python3
"""FBQ-411 / CoS-065 Tier-0 Matchup #2 (t2713u/t2714u):
NHL Goalie, PP-Unit & Shot-Suppression Matchups for Near-Certain YES Floors
& Extreme NO Ceilings.

Research only. Read-only derived inputs + read-only SQLite (?mode=ro) on
research/line_movement/shadow_logger/shadow_quotes.db (the file named
research/strategy_lab/shadow_quotes.db in the task brief does not exist;
the verified shadow quote store is under research/line_movement/shadow_logger/).

CoS-064 guardrails enforced:
  1. No synthetic-ask ROI claims (no translated_main_fair rows; historical
     real-vig sportsbook consensus with vig included in asks; F3 real Kalshi
     asks with spread<=0.05, exact ceil taker fee, void/scalar-DNP excluded).
  2. ET slate_date joins everywhere (UTC timestamps converted to
     America/New_York), full multi-date quote_time_log + results.jsonl audit.
  3. Maker ROI uses shadow_quotes.db fill-conditional adverse-selection sim
     with min ask <= bid (L) and L+1c pretip, reporting E[y|fill].

Outputs:
  fbq411_cos065_nhl_matchup_goalie_pp_shot_suppression_locks.json
  fbq411_cos065_nhl_matchup_goalie_pp_shot_suppression_locks.md
  + 5-line verified summary appended to MASTER_FINDINGS.md
No bets, no live APIs, no secrets, no writes outside research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import sqlite3
import unicodedata
import zlib
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
DATASET_PATH = os.path.join(RUN, "fs_nhl_dataset.parquet")
CONTRACTS_PATH = os.path.join(RUN, "fs_nhl_contracts_features.parquet")
TEAM_GAMES_PATH = os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl")
GOALIE_FLAGS_PATH = os.path.join(ROOT, "research", "nhl", "goalie_features_cache", "team_goalie_flags.pkl")
BOX_DIR = os.path.join(ROOT, "data", "raw", "nhl_box")
NEAR_TIP_GLOB = os.path.join(ROOT, "research", "nhl", "near_tip", "nhl_near_tip_*.json")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHADOW_DB = os.path.join(ROOT, "research", "line_movement", "shadow_logger", "shadow_quotes.db")
OUT_STEM = "fbq411_cos065_nhl_matchup_goalie_pp_shot_suppression_locks"
JSON_PATH = os.path.join(RUN, OUT_STEM + ".json")
MD_PATH = os.path.join(RUN, OUT_STEM + ".md")
MASTER_PATH = os.path.join(RUN, "MASTER_FINDINGS.md")

ET = ZoneInfo("America/New_York")
SEED = 4112026
B_BOOT = 1000
BAD_MMDD = {"11-28", "11-29"}
FEE_TAKER = 0.07
FEE_MAKER = 0.0
FEE_MAKER_STRESS = 0.0175
SPREAD_MAX = 0.05
HIST_ASKFAIR_MAX = 0.08
HIST_VIG_MAX = 0.12
HIST_MIN_BOOKS = 2
BAND_LO, BAND_HI = 0.80, 0.99
BAND90_LO = 0.90
MIN_SEL = 20

LEAGUE_SOG = 30.0
LEAGUE_PENS = 3.5
LEAGUE_SV = 0.900
TEAM_W = 8.0
SV_SHOTS = 100.0
ROLL_N = 10

POS_PRIOR_F = dict(pp_share=0.35, toi=15.5, sog_rate=8.52, point_rate=2.01,
                   goal_rate=0.85, assist_rate=1.16)
POS_PRIOR_D = dict(pp_share=0.18, toi=19.0, sog_rate=4.26, point_rate=0.66,
                   goal_rate=0.22, assist_rate=0.44)

TEAM_ALIAS = {"WIN": "WPG", "WAS": "WSH", "TB": "TBL", "LA": "LAK",
              "SJ": "SJS", "NJ": "NJD", "ARI": "UTA"}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": ["2024-25"]},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": ["2025-26"]},
]

FEAT_COLS = [
    "line", "k", "side_yes", "pos_D", "home", "n_prior", "toi_prior",
    "pp_share_prior", "sog_rate60_prior", "point_rate60_prior",
    "goal_rate60_prior", "assist_rate60_prior",
    "opp_sog_a10", "opp_pen10", "opp_sv10", "opp_goalie_sv10",
]

# Pre-registered matchup buckets (<=10, fixed definitions; thresholds train-only).
BUCKETS = [
    {"name": "YES_PP1_PEN_SOG", "side": "YES",
     "desc": "YES; pp_share>=q60 & opp_pen10>=q50 & opp_sog_a10>=q50"},
    {"name": "YES_SOG_LOOSE", "side": "YES",
     "desc": "YES; sog_rate>=q75 & opp_sog_a10>=q67 & opp_sv10<=q50"},
    {"name": "YES_PP1_WEAKSV", "side": "YES",
     "desc": "YES; pp_share>=q60 & opp_sv10<=q33"},
    {"name": "YES_PTS_LOOSE", "side": "YES",
     "desc": "YES; point_rate>=q75 & opp_sog_a10>=q67"},
    {"name": "YES_PP1_PEN", "side": "YES",
     "desc": "YES; pp_share>=q60 & opp_pen10>=q67"},
    {"name": "NO_LOWTOI_LOWPEN", "side": "NO",
     "desc": "NO; toi<=q25 & pp_share<=q33 & opp_pen10<=q33"},
    {"name": "NO_LOWTOI_SUPP", "side": "NO",
     "desc": "NO; toi<=q25 & opp_sog_a10<=q33 & opp_sv10>=q67"},
    {"name": "NO_LOWSHT_SUPP", "side": "NO",
     "desc": "NO; sog_rate<=q25 & opp_sog_a10<=q33 & opp_sv10>=q50"},
    {"name": "NO_BOTTOM6_ELITE", "side": "NO",
     "desc": "NO; toi<=q25 & pp_share<=q33 & opp_sv10>=q67"},
    {"name": "NO_LOWPP_SUPP", "side": "NO",
     "desc": "NO; pp_share<=q33 & opp_pen10<=q33 & opp_sog_a10<=q33"},
]


def log(msg):
    print(f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] {msg}", flush=True)


def dseed(*parts):
    s = "|".join(str(p) for p in parts)
    return (SEED + zlib.crc32(s.encode("utf-8"))) % (2 ** 31 - 1)


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not math.isfinite(o) else o
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def bh_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * n / rank)
        q[i] = prev
    return np.minimum(q, 1.0)


def holm_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        prev = min(1.0, max(prev, (n - rank + 1) * p[i]))
        q[i] = prev
    return q


def ceil_fee(price, rate):
    price = np.asarray(price, float)
    return np.ceil(rate * price * (1.0 - price) * 100.0 - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35, 35)))


def cluster_codes(vals):
    codes, uniq = pd.factorize(pd.Series(vals).astype(str))
    return np.asarray(codes, dtype=np.int64), len(uniq)


def boot_idx(k, seed):
    rng = np.random.default_rng(seed)
    return rng.integers(0, k, size=(B_BOOT, k))


def boot_ratio_ci(num, den, codes, k, idx):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    sn = np.bincount(codes, weights=num, minlength=k)
    sd = np.bincount(codes, weights=den, minlength=k)
    bd = sd[idx].sum(axis=1)
    bn = sn[idx].sum(axis=1)
    est = np.divide(bn, bd, out=np.full(B_BOOT, np.nan), where=bd > 0)
    est = est[np.isfinite(est)]
    obs = float(num.sum() / den.sum()) if den.sum() > 0 else float("nan")
    if len(est) == 0:
        return obs, float("nan"), float("nan"), float("nan")
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = (np.sum(est <= 0) + 1) / (len(est) + 1)
    return obs, float(lo), float(hi), float(min(1.0, pv))


def boot_mean_vals(vals, codes, k, idx):
    vals = np.asarray(vals, float)
    s = np.bincount(codes, weights=vals, minlength=k)
    c = np.bincount(codes, minlength=k).astype(float)
    den = c[idx].sum(axis=1)
    est = np.divide(s[idx].sum(axis=1), den, out=np.full(B_BOOT, np.nan), where=den > 0)
    est = est[np.isfinite(est)]
    obs = float(vals.mean())
    if len(est) == 0:
        return obs, float("nan"), float("nan"), float("nan")
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = (np.sum(est <= 0) + 1) / (len(est) + 1)
    return obs, float(lo), float(hi), float(min(1.0, pv))


def boot_diff_sel(base_vals, sel_mask, codes, k, idx):
    base_vals = np.asarray(base_vals, float)
    sel_mask = np.asarray(sel_mask, bool)
    ba = np.bincount(codes, weights=base_vals, minlength=k)
    ca = np.bincount(codes, minlength=k).astype(float)
    bs = np.bincount(codes[sel_mask], weights=base_vals[sel_mask], minlength=k)
    cs = np.bincount(codes[sel_mask], minlength=k).astype(float)
    den_a = ca[idx].sum(axis=1)
    den_s = cs[idx].sum(axis=1)
    ma = np.divide(ba[idx].sum(axis=1), den_a, out=np.full(B_BOOT, np.nan), where=den_a > 0)
    ms = np.divide(bs[idx].sum(axis=1), den_s, out=np.full(B_BOOT, np.nan), where=den_s > 0)
    est = ma - ms
    est = est[np.isfinite(est)]
    if not sel_mask.any():
        return float("nan"), float("nan"), float("nan"), float("nan")
    obs = float(base_vals.mean() - base_vals[sel_mask].mean())
    if len(est) == 0:
        return obs, float("nan"), float("nan"), float("nan")
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = (np.sum(est <= 0) + 1) / (len(est) + 1)
    return obs, float(lo), float(hi), float(min(1.0, pv))


def norm_name(s):
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().strip().replace("'", "").replace(".", " ").replace("-", " ")
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def name_key(s):
    parts = norm_name(s).split()
    if not parts:
        return ("", "")
    last = parts[-1]
    ini = parts[0][0] if len(parts) > 1 else ""
    return (last, ini)


def norm_team(s):
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return ""
    s = str(s).strip().upper()
    return TEAM_ALIAS.get(s, s)


def to_et_date(ts_series):
    t = pd.to_datetime(ts_series, utc=True, errors="coerce")
    return t.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


# =====================================================================
# 1) Verified pre-tip goalie confirmations (strict captured_at guard)
# =====================================================================
def load_verified_pretip_goalies():
    rows = []
    rejected = {"post_tip_or_unstamped": 0, "non_confirmed": 0, "no_start": 0}
    files = sorted(glob.glob(NEAR_TIP_GLOB))
    for f in files:
        try:
            d = json.load(open(f))
        except Exception:
            continue
        for gid, g in (d.get("games") or {}).items():
            st = pd.to_datetime(g.get("start_time_utc"), utc=True, errors="coerce")
            snap = pd.to_datetime(g.get("snapshot_pt"), utc=True, errors="coerce")
            if pd.isna(st):
                rejected["no_start"] += 1
                continue
            for side, team_key in [("away_goalie", "away"), ("home_goalie", "home")]:
                gl = g.get(side) or {}
                team = norm_team(g.get(team_key))
                status = str(gl.get("status", "")).upper()
                if status != "CONFIRMED":
                    rejected["non_confirmed"] += 1
                    continue
                upd = pd.to_datetime(gl.get("status_updated_utc"), utc=True, errors="coerce")
                ok_snap = pd.notna(snap) and snap < st - pd.Timedelta(minutes=5)
                ok_upd = pd.isna(upd) or upd < st - pd.Timedelta(minutes=5)
                if not (ok_snap and ok_upd):
                    rejected["post_tip_or_unstamped"] += 1
                    continue
                rows.append({
                    "src": os.path.basename(f), "box_gid": str(gid), "team": team,
                    "slate_date": st.tz_convert(ET).strftime("%Y-%m-%d"),
                    "name": gl.get("name"), "start_utc": st, "captured_at": snap,
                    "status_updated_utc": upd,
                })
    df = pd.DataFrame(rows)
    if len(df):
        df["key"] = df["slate_date"] + "|" + df["team"]
        df = df.sort_values("captured_at").drop_duplicates("key", keep="first").reset_index(drop=True)
    audit = {
        "near_tip_files": len(files),
        "verified_pretip_goalie_rows": int(len(df)),
        "verified_pretip_goalie_games": int(df["box_gid"].nunique()) if len(df) else 0,
        "verified_pretip_dates": sorted(df["slate_date"].unique().tolist()) if len(df) else [],
        "rejected": rejected,
        "dfo_lines_db_opened": False,
        "pre_tip_rule": "snapshot_pt < start_time_utc - 5min AND status_updated_utc < start_time_utc - 5min; CONFIRMED only; post-puck-drop rows dropped",
    }
    return df, audit


# =====================================================================
# 2) Causal team + goalie feature panel (strictly prior games)
# =====================================================================
def parse_box_team_and_players():
    team_rows = []
    player_rows = []
    goalie_rows = []
    files = sorted(glob.glob(os.path.join(BOX_DIR, "*.json")))
    for path in files:
        try:
            d = json.load(open(path))
        except Exception:
            continue
        if d.get("gameState") not in ("OFF", "FINAL"):
            continue
        if not d.get("awayTeam") or not d.get("homeTeam"):
            continue
        gid = str(d.get("id"))
        st = pd.to_datetime(d.get("startTimeUTC"), utc=True, errors="coerce")
        if pd.isna(st):
            continue
        slate = st.tz_convert(ET).strftime("%Y-%m-%d")
        away = norm_team(d["awayTeam"].get("abbrev"))
        home = norm_team(d["homeTeam"].get("abbrev"))
        pbg = d.get("playerByGameStats") or {}
        team_pim = {}
        team_saves = {}
        team_shots = {}
        for side, team, opp in [("awayTeam", away, home), ("homeTeam", home, away)]:
            sd = pbg.get(side) or {}
            pim_sum = 0.0
            n_sk = 0
            for grp in ("forwards", "defense"):
                for p in sd.get(grp, []):
                    try:
                        toi = float(str(p.get("toi", "0:00")).split(":")[0]) + float(str(p.get("toi", "0:00")).split(":")[1]) / 60.0
                    except Exception:
                        toi = 0.0
                    if toi <= 0:
                        continue
                    n_sk += 1
                    pim_sum += float(p.get("pim", 0) or 0)
                    player_rows.append({
                        "gid": gid, "slate_date": slate, "start_dt": st, "team": team,
                        "opp": opp, "home": int(team == home), "pid": str(p.get("playerId")),
                        "name": (p.get("name") or {}).get("default", ""),
                        "pos": "D" if grp == "defense" else "F",
                        "toi": toi, "goals": float(p.get("goals", 0) or 0),
                        "assists": float(p.get("assists", 0) or 0),
                        "points": float(p.get("points", 0) or 0),
                        "sog": float(p.get("sog", 0) or 0),
                    })
            save_sum, shot_sum, gl_pid, gl_name, gl_starter = 0.0, 0.0, None, None, False
            for g in sd.get("goalies", []):
                try:
                    t = float(str(g.get("toi", "0:00")).split(":")[0]) + float(str(g.get("toi", "0:00")).split(":")[1]) / 60.0
                except Exception:
                    t = 0.0
                if t <= 0:
                    continue
                sh = g.get("shotsAgainst")
                sv = g.get("saves")
                if sh is None or sv is None:
                    ss = str(g.get("saveShotsAgainst", "0/0")).split("/")
                    try:
                        sv, sh = float(ss[0]), float(ss[1])
                    except Exception:
                        sv, sh = 0.0, 0.0
                save_sum += float(sv or 0)
                shot_sum += float(sh or 0)
                is_st = bool(g.get("starter"))
                if is_st or gl_pid is None:
                    if is_st or not gl_starter:
                        gl_pid = str(g.get("playerId"))
                        gl_name = (g.get("name") or {}).get("default", "")
                        gl_starter = is_st
            team_pim[team] = pim_sum if n_sk > 0 else np.nan
            team_saves[team] = save_sum if shot_sum > 0 else np.nan
            team_shots[team] = shot_sum if shot_sum > 0 else np.nan
            goalie_rows.append({"gid": gid, "team": team, "goalie": gl_pid,
                                "starter_name": gl_name})
        for side, team, opp in [("awayTeam", away, home), ("homeTeam", home, away)]:
            team_rows.append({
                "gid": gid, "season": "2026-27", "slate_date": slate, "start_dt": st,
                "team": team, "opp": opp, "home": int(team == home),
                "gf": float(d[side].get("score", 0) or 0),
                "ga": float(d["homeTeam" if side == "awayTeam" else "awayTeam"].get("score", 0) or 0),
                "sog_f": float(d[side].get("sog", 0) or 0),
                "sog_a": float(d["homeTeam" if side == "awayTeam" else "awayTeam"].get("sog", 0) or 0),
                "pens": team_pim[team] / 2.0 if np.isfinite(team_pim.get(team, np.nan)) else np.nan,
                "saves": team_saves[team], "shots": team_shots[team],
                "en_ga": np.nan,
            })
    tr = pd.DataFrame(team_rows).drop_duplicates(["gid", "team"], keep="first")
    pr = pd.DataFrame(player_rows).drop_duplicates(["gid", "pid"], keep="first")
    gr = pd.DataFrame(goalie_rows).drop_duplicates(["gid", "team"], keep="first")
    return tr, pr, gr, len(files)


def build_team_feature_panel():
    tg = pd.read_pickle(TEAM_GAMES_PATH)
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["start_dt"] = pd.to_datetime(tg["start"], utc=True, errors="coerce")
    tg["slate_date"] = to_et_date(tg["start"])
    tg["home"] = tg["home"].astype(int)
    tg["season"] = tg["season"].astype(int).map({2023: "2023-24", 2024: "2024-25",
                                                 2025: "2025-26", 2026: "2026-27"})
    tg["en_ga"] = pd.to_numeric(tg.get("en_ga"), errors="coerce")
    tg["saves"] = (tg["sog_a"] - (tg["ga"] - tg["en_ga"].fillna(0.0))).clip(lower=0, upper=tg["sog_a"])
    tg["shots"] = tg["sog_a"]
    tg["goalie"] = tg["goalie"].astype(str)
    tg["starter_name"] = np.nan
    keep = ["gid", "season", "slate_date", "start_dt", "team", "opp", "home", "gf", "ga",
            "sog_f", "sog_a", "pens", "saves", "shots", "goalie", "starter_name"]
    tg = tg[keep].copy()

    btr, bpr, bgr, n_box_files = parse_box_team_and_players()
    tg_gids = set(tg["gid"].unique())
    btr_new = btr[~btr["gid"].isin(tg_gids)].copy()
    btr_new = btr_new.merge(bgr[["gid", "team", "goalie", "starter_name"]], on=["gid", "team"], how="left")
    team_all = pd.concat([tg, btr_new[keep]], ignore_index=True)
    team_all = team_all.sort_values(["team", "start_dt", "gid"]).reset_index(drop=True)
    # fill missing team pens proxy with league prior before rolling (box games missing stats)
    team_all["pens_f"] = pd.to_numeric(team_all["pens"], errors="coerce").fillna(LEAGUE_PENS)
    team_all["sog_a_f"] = pd.to_numeric(team_all["sog_a"], errors="coerce").fillna(LEAGUE_SOG)
    team_all["saves_f"] = pd.to_numeric(team_all["saves"], errors="coerce").fillna(LEAGUE_SV * team_all["sog_a_f"])
    team_all["shots_f"] = pd.to_numeric(team_all["shots"], errors="coerce").fillna(team_all["sog_a_f"])
    g = team_all.groupby("team", sort=False)
    team_all["n_prior"] = g.cumcount().astype(float)
    n10 = np.minimum(team_all["n_prior"].values, float(ROLL_N))
    team_all = team_all.sort_values(["team", "start_dt", "gid"]).reset_index(drop=True)
    g = team_all.groupby("team", sort=False)
    for src, out_col in [("sog_a_f", "sog_s10"), ("pens_f", "pen_s10"),
                         ("saves_f", "saves_s10"), ("shots_f", "shots_s10")]:
        team_all[out_col] = g[src].transform(
            lambda x: x.shift(1).rolling(ROLL_N, min_periods=0).sum()).fillna(0.0)
    team_all["sog_a10_own"] = (team_all["sog_s10"] + TEAM_W * LEAGUE_SOG) / (n10 + TEAM_W)
    team_all["pen10_own"] = (team_all["pen_s10"] + TEAM_W * LEAGUE_PENS) / (n10 + TEAM_W)
    team_all["sv10_own"] = (team_all["saves_s10"] + SV_SHOTS * LEAGUE_SV) / (team_all["shots_s10"] + SV_SHOTS)

    # starter-goalie prior SV% (retrospective starter identity, documented; strict prior outcomes)
    gk = team_all[team_all["goalie"].notna() & ~team_all["goalie"].isin(["None", "nan", ""])].copy()
    gk = gk.sort_values(["goalie", "start_dt", "gid"]).reset_index(drop=True)
    gg = gk.groupby("goalie", sort=False)
    gk["g_saves_s10"] = gg["saves_f"].transform(
        lambda x: x.shift(1).rolling(ROLL_N, min_periods=0).sum()).fillna(0.0)
    gk["g_shots_s10"] = gg["shots_f"].transform(
        lambda x: x.shift(1).rolling(ROLL_N, min_periods=0).sum()).fillna(0.0)
    gk["goalie_sv10_own"] = (gk["g_saves_s10"] + SV_SHOTS * LEAGUE_SV) / (gk["g_shots_s10"] + SV_SHOTS)
    team_all = team_all.merge(gk[["gid", "team", "goalie_sv10_own"]], on=["gid", "team"], how="left")

    # attach opponent's entering-game features by (gid, opp)
    oppf = team_all[["gid", "team", "sog_a10_own", "pen10_own", "sv10_own", "goalie_sv10_own"]].copy()
    oppf.columns = ["gid", "opp", "opp_sog_a10", "opp_pen10", "opp_sv10", "opp_goalie_sv10"]
    team_all = team_all.merge(oppf, on=["gid", "opp"], how="left")
    # lookup by (slate_date, team) for F3 legs (ESPN quote game_id differs from NHL gid)
    date_lookup = team_all.sort_values(["slate_date", "team", "start_dt"]).drop_duplicates(
        ["slate_date", "team"], keep="last").set_index(["slate_date", "team"])
    meta = {
        "box_files_scanned": int(n_box_files),
        "box_team_rows": int(len(btr)),
        "box_game_rows_added": int(len(btr_new)),
        "team_panel_rows": int(len(team_all)),
        "team_panel_seasons": team_all.groupby("season").size().to_dict(),
        "date_min": str(team_all["slate_date"].min()),
        "date_max": str(team_all["slate_date"].max()),
        "pens_proxy_box": "sum(skater pim)/2 for 2026-27 box games beyond team_games coverage",
        "sv_prior": f"({SV_SHOTS}*{LEAGUE_SV} shrinkage, rolling prior {ROLL_N} team-games)",
        "goalie_sv": "starter goalie prior SV% from strictly prior starts (retrospective starter identity; pre-tip guard applied for F3)",
        "sog_a10": f"opponent shots-allowed/60 proxy: team shots against per game, prior-{ROLL_N} shrunk to {LEAGUE_SOG}",
    }
    return team_all, date_lookup, meta, bpr


# =====================================================================
# 3) Dataset features + ET slate_date
# =====================================================================
def load_dataset_features():
    import pyarrow.parquet as pq
    avail = set(pq.read_schema(DATASET_PATH).names)
    cols = ["gid", "pid", "name", "team", "opp", "date", "start_dt", "season", "pos_D",
            "pp_share_prior", "toi_prior", "sog_rate60_prior", "point_rate60_prior",
            "goal_rate60_prior", "assist_rate60_prior", "n_prior", "home",
            "y_points", "y_sog"]
    d = pd.read_parquet(DATASET_PATH, columns=[c for c in cols if c in avail])
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    d["team"] = d["team"].map(norm_team)
    d["opp"] = d["opp"].map(norm_team)
    d["slate_date"] = to_et_date(d["start_dt"])
    d["slate_date"] = d["slate_date"].fillna(d["date"].astype(str))
    d["home"] = pd.to_numeric(d["home"], errors="coerce").fillna(0).astype(int)
    d = d.drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)
    return d


# =====================================================================
# 4) Historical real-vig legs (2023-24..2025-26)
# =====================================================================
def build_historical_legs(ds):
    c = pd.read_parquet(CONTRACTS_PATH)
    c["gid"] = c["gid"].astype(str)
    c["pid"] = c["pid"].astype(str)
    c["stat"] = c["stat"].astype(str)
    c = c[(c["join_ok"] == True) & (c["outcome_match"] == True)].copy()
    c = c[c["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    # ET slate_date from dataset start_dt via gid
    gmap = ds[["gid", "slate_date"]].drop_duplicates("gid")
    c = c.drop(columns=["date"], errors="ignore").merge(gmap, on="gid", how="left")
    c["slate_date"] = c["slate_date"].fillna(c["gid"])
    c["mmdd"] = c["slate_date"].astype(str).str[5:10]
    nov_excluded = int(c["mmdd"].isin(BAD_MMDD).sum())
    c = c[~c["mmdd"].isin(BAD_MMDD)].copy()
    books_ok = c["books"] >= HIST_MIN_BOOKS
    n_books_lt = int((~books_ok).sum())
    c = c[books_ok].copy()

    # join player features + team/opp from dataset
    dcols = ["gid", "pid", "team", "opp", "pos_D", "pp_share_prior", "toi_prior",
             "sog_rate60_prior", "point_rate60_prior", "goal_rate60_prior",
             "assist_rate60_prior", "n_prior", "home"]
    dsub = ds[dcols].copy()
    c = c.merge(dsub, on=["gid", "pid"], how="left", suffixes=("", "_ds"))

    # real-vig ask and fair
    c["ask_yes"] = 1.0 / pd.to_numeric(c["over_decimal"], errors="coerce")
    c["ask_no"] = 1.0 / pd.to_numeric(c["under_decimal"], errors="coerce")
    c["fair_yes"] = pd.to_numeric(c["market_p"], errors="coerce")
    c["fair_no"] = 1.0 - c["fair_yes"]
    vig = 1.0 / pd.to_numeric(c["over_decimal"], errors="coerce") + 1.0 / pd.to_numeric(c["under_decimal"], errors="coerce") - 1.0
    c["vig"] = vig
    valid_ask = (c["ask_yes"].between(0.01, 0.99)) & (c["ask_no"].between(0.01, 0.99))
    valid_vig = vig.between(-0.02, HIST_VIG_MAX)
    fair_ok = ((c["ask_yes"] - c["fair_yes"]).between(-0.03, HIST_ASKFAIR_MAX)
               & (c["ask_no"] - c["fair_no"]).between(-0.03, HIST_ASKFAIR_MAX))
    audit = {
        "contracts_rows_23_26": int(len(c)),
        "nov_28_29_excluded": nov_excluded,
        "books_lt2_excluded": n_books_lt,
        "ask_out_of_range_excluded": int((~valid_ask).sum()),
        "vig_out_of_range_excluded": int((~valid_vig).sum()),
        "ask_fair_out_of_range_excluded": int((~fair_ok).sum()),
        "translated_main_fair_excluded_rows": 0,
        "price_source": "real-vig multi-book sportsbook consensus (fs_nhl_contracts_features: over_decimal/under_decimal include vig; market_p is proportional de-vig fair)",
    }
    c = c[valid_ask & valid_vig & fair_ok].copy()
    band_audit = {}
    for season, g in c.groupby("season"):
        band_audit[season] = {
            "YES_band80": int(((g["ask_yes"] >= BAND_LO) & (g["ask_yes"] <= BAND_HI)).sum()),
            "YES_band90": int(((g["ask_yes"] >= BAND90_LO) & (g["ask_yes"] <= BAND_HI)).sum()),
            "NO_band80": int(((g["ask_no"] >= BAND_LO) & (g["ask_no"] <= BAND_HI)).sum()),
            "NO_band90": int(((g["ask_no"] >= BAND90_LO) & (g["ask_no"] <= BAND_HI)).sum()),
            "YES_fair_ge80": int((g["fair_yes"] >= 0.80).sum()),
            "NO_fair_ge80": int((g["fair_no"] >= 0.80).sum()),
        }
    audit["near_certain_band_counts_by_season"] = band_audit
    return c, audit


def attach_team_feats_hist(c, team_all):
    tf = team_all[["gid", "team", "sog_a10_own", "pen10_own", "sv10_own", "goalie_sv10_own"]].copy()
    tf.columns = ["gid", "opp", "opp_sog_a10", "opp_pen10", "opp_sv10", "opp_goalie_sv10"]
    c = c.merge(tf, on=["gid", "opp"], how="left", validate="many_to_one")
    # fallbacks
    c["opp_sog_a10"] = c["opp_sog_a10"].fillna(LEAGUE_SOG)
    c["opp_pen10"] = c["opp_pen10"].fillna(LEAGUE_PENS)
    c["opp_sv10"] = c["opp_sv10"].fillna(LEAGUE_SV)
    c["opp_goalie_sv10"] = c["opp_goalie_sv10"].fillna(c["opp_sv10"])
    return c


def contract_to_legs(c):
    yes = c.copy()
    yes["side"] = "YES"
    yes["side_yes"] = 1
    yes["ask"] = c["ask_yes"].values
    yes["fair"] = c["fair_yes"].values
    yes["hit"] = c["y"].astype(float).values
    no = c.copy()
    no["side"] = "NO"
    no["side_yes"] = 0
    no["ask"] = c["ask_no"].values
    no["fair"] = c["fair_no"].values
    no["hit"] = 1.0 - c["y"].astype(float).values
    legs = pd.concat([yes, no], ignore_index=True)
    legs["band80"] = (legs["ask"] >= BAND_LO) & (legs["ask"] <= BAND_HI)
    legs["band90"] = (legs["ask"] >= BAND90_LO) & (legs["ask"] <= BAND_HI)
    legs["gid"] = legs["gid"].astype(str)
    legs["slate_date"] = legs["slate_date"].astype(str)
    return legs


# =====================================================================
# 5) F3 Dec-2026 real Kalshi legs (quote_time_log + results.jsonl + box)
# =====================================================================
def load_f3_snapshots():
    cols = ["snapshot_ts_utc", "series", "event_ticker", "ticker", "line", "game_id",
            "game_start_utc", "minutes_to_tip", "pregame", "ask_valid",
            "yes_bid", "yes_ask", "no_bid", "no_ask", "player", "team",
            "market_status"]
    fs = sorted(glob.glob(SNAP_GLOB))
    chunks = []
    nhl_files = 0
    for f in fs:
        x = pd.read_parquet(f, columns=cols)
        x = x[x["series"] == "KXNHLPTS"]
        if len(x):
            nhl_files += 1
            chunks.append(x)
    d = pd.concat(chunks, ignore_index=True) if chunks else pd.DataFrame(columns=cols)
    d["snapshot_ts_utc"] = pd.to_datetime(d["snapshot_ts_utc"], utc=True, errors="coerce")
    d["game_start_utc"] = pd.to_datetime(d["game_start_utc"], utc=True, errors="coerce")
    d["slate_date"] = to_et_date(d["game_start_utc"])
    raw_rows = len(d)
    raw_tickers = d["ticker"].nunique()
    raw_dates = d["slate_date"].nunique()
    m_pregame = d["pregame"] == True
    m_valid = d["ask_valid"] == True
    m_pre = (d["minutes_to_tip"] > 5) & (d["snapshot_ts_utc"] < d["game_start_utc"] - pd.Timedelta(minutes=5))
    m_active = d["market_status"].fillna("active").astype(str).str.lower().eq("active")
    d = d[m_pregame & m_valid & m_pre & m_active].copy()
    d = d.sort_values("snapshot_ts_utc").drop_duplicates("ticker", keep="last").reset_index(drop=True)
    audit = {
        "snapshot_files_scanned": len(fs),
        "nhl_pts_snapshot_files": nhl_files,
        "raw_rows": int(raw_rows),
        "raw_unique_tickers": int(raw_tickers),
        "raw_snapshot_dates": int(raw_dates),
        "after_pretip_filters_rows": int(len(d)),
        "after_pretip_filters_tickers": int(d["ticker"].nunique()),
        "after_pretip_filters_dates": int(d["slate_date"].nunique()),
        "pre_tip_guard": "pregame=True, ask_valid=True, minutes_to_tip>5, snapshot_ts_utc < game_start_utc-5min, status active",
    }
    return d, audit


def load_results_index():
    res = {}
    for line in open(RESULTS_PATH):
        try:
            r = json.loads(line)
        except Exception:
            continue
        t = r.get("ticker")
        if t:
            res[t] = r
    return res


def build_box_player_lookup(bpr):
    keys = {}
    collisions = 0
    for r in bpr.itertuples(index=False):
        last, ini = name_key(r.name)
        if not last:
            continue
        k = (r.slate_date, r.team, last, ini)
        if k in keys:
            collisions += 1
            continue
        keys[k] = r
    return keys, collisions


def build_f3_legs(snap, results, team_all, ds, verified_goalies, bpr, box_team_rows):
    # join results
    snap = snap.copy()
    snap["result"] = snap["ticker"].map(lambda t: (results.get(t) or {}).get("result"))
    snap["settle_status"] = snap["ticker"].map(lambda t: (results.get(t) or {}).get("status"))
    joined = snap[snap["result"].notna()].copy()
    status_counts = joined["settle_status"].value_counts(dropna=False).to_dict()
    result_counts = joined["result"].value_counts(dropna=False).to_dict()
    binary = joined[(joined["result"].isin(["yes", "no"])) & (joined["settle_status"] == "finalized")].copy()
    void_scalar_excluded = int(((joined["result"].isin(["yes", "no"]) == False) | (joined["settle_status"] != "finalized")).sum())

    # player/outcome match from box (ET slate_date, team, last name+initial)
    keys, collisions = build_box_player_lookup(bpr)
    recs = []
    for r in binary.itertuples(index=False):
        last, ini = name_key(r.player)
        rec = keys.get((r.slate_date, norm_team(r.team), last, ini)) if last else None
        recs.append(rec)
    binary["box"] = recs
    binary["box_match"] = binary["box"].notna()
    binary["box_points"] = [float(rec.points) if rec is not None else np.nan for rec in binary["box"]]
    binary["box_toi"] = [float(rec.toi) if rec is not None else np.nan for rec in binary["box"]]
    binary["box_gid"] = [str(rec.gid) if rec is not None else None for rec in binary["box"]]
    binary["box_opp"] = [norm_team(rec.opp) if rec is not None else None for rec in binary["box"]]
    binary["box_home"] = [int(rec.home) if rec is not None else np.nan for rec in binary["box"]]
    binary["y_box_yes"] = (binary["box_points"] > pd.to_numeric(binary["line"], errors="coerce")).astype(float)
    matched = binary[binary["box_match"]].copy()
    agree = (matched["y_box_yes"] == (matched["result"] == "yes").astype(float))
    matched["y_yes"] = (matched["result"] == "yes").astype(float)

    # player feature history from fs_nhl_dataset 2026-27 (as-of game date, strictly prior features)
    s26 = ds[ds["season"] == "2026-27"].copy()
    s26["last"], s26["ini"] = zip(*[name_key(x) for x in s26["name"]])
    s26 = s26.sort_values(["slate_date", "gid"])
    hist = {}
    for (team, last, ini), g in s26.groupby(["team", "last", "ini"], sort=False):
        hist[(team, last, ini)] = list(g.itertuples(index=False))
    pfeat_cols = ["pp_share_prior", "toi_prior", "sog_rate60_prior", "point_rate60_prior",
                  "goal_rate60_prior", "assist_rate60_prior", "pos_D", "n_prior"]
    feat_rows = []
    stale_n = 0
    matched_feat = 0
    for r in matched.itertuples(index=False):
        last, ini = name_key(r.player)
        team = norm_team(r.team)
        rows = hist.get((team, last, ini))
        row = None
        if rows:
            prior = [x for x in rows if str(x.slate_date) <= r.slate_date]
            if prior:
                row = prior[-1]
        if row is not None:
            matched_feat += 1
            if str(row.slate_date) < r.slate_date:
                stale_n += 1
            vals = {c: float(getattr(row, c)) if pd.notna(getattr(row, c)) else np.nan for c in pfeat_cols}
            vals["pos_D"] = int(vals["pos_D"]) if np.isfinite(vals["pos_D"]) else 0
            vals["n_prior"] = vals["n_prior"] if np.isfinite(vals["n_prior"]) else 0.0
            stale = str(row.slate_date) < r.slate_date
        else:
            posd = 0
            prior = POS_PRIOR_F
            vals = dict(pp_share_prior=prior["pp_share"], toi_prior=prior["toi"],
                        sog_rate60_prior=prior["sog_rate"], point_rate60_prior=prior["point_rate"],
                        goal_rate60_prior=prior["goal_rate"], assist_rate60_prior=prior["assist_rate"],
                        pos_D=posd, n_prior=0.0)
            stale = True
            stale_n += 1
        vals["stale_player_feature"] = bool(stale)
        feat_rows.append(vals)
    fdf = pd.DataFrame(feat_rows)
    matched = pd.concat([matched.reset_index(drop=True), fdf], axis=1)

    # opponent features from team_all lookup by (slate_date, team)
    tl = team_all.sort_values(["slate_date", "team", "start_dt"]).drop_duplicates(
        ["slate_date", "team"], keep="last").set_index(["slate_date", "team"])
    opp_feats = []
    near_keys = set(verified_goalies["key"]) if len(verified_goalies) else set()
    gflag_pp = None
    try:
        gf = pd.read_pickle(GOALIE_FLAGS_PATH)
        gf["date"] = pd.to_datetime(gf["date"]).dt.strftime("%Y-%m-%d")
        gf["team"] = gf["team"].map(norm_team)
        gf["opp"] = gf["opp"].map(norm_team)
        gflag_pp = gf.drop_duplicates(["date", "team"], keep="last").set_index(["date", "team"])
    except Exception:
        gflag_pp = None
    for r in matched.itertuples(index=False):
        team = norm_team(r.team)
        opp = norm_team(r.box_opp) if r.box_opp else ""
        own = tl.iloc[0] if False else None
        try:
            each = tl.loc[(r.slate_date, team)]
            opp_row = tl.loc[(r.slate_date, opp)] if opp else None
        except Exception:
            each = None
            opp_row = None
        if opp_row is not None:
            osog = float(opp_row["sog_a10_own"]) if pd.notna(opp_row["sog_a10_own"]) else LEAGUE_SOG
            open10 = float(opp_row["pen10_own"]) if pd.notna(opp_row["pen10_own"]) else LEAGUE_PENS
            osv = float(opp_row["sv10_own"]) if pd.notna(opp_row["sv10_own"]) else LEAGUE_SV
            ogsv_raw = float(opp_row["goalie_sv10_own"]) if pd.notna(opp_row.get("goalie_sv10_own", np.nan)) else osv
        else:
            osog, open10, osv, ogsv_raw = LEAGUE_SOG, LEAGUE_PENS, LEAGUE_SV, LEAGUE_SV
        # enforce pre-tip guard on starter-goalie feature: only use if opponent goalie CONFIRMED pre-tip
        conf_key = f"{r.slate_date}|{opp}"
        confirmed_pretip = conf_key in near_keys
        if confirmed_pretip:
            # name consistency check against box starter name
            bname = opp_row.get("starter_name") if opp_row is not None else None
            if bname is not None and pd.notna(bname):
                lst, ini = name_key(bname)
                vg = verified_goalies[verified_goalies["key"] == conf_key]
                vname = vg.iloc[0]["name"] if len(vg) else ""
                vlst, vini = name_key(vname)
                if lst != vlst:
                    confirmed_pretip = False
            ogsv = ogsv_raw if confirmed_pretip else osv
        else:
            ogsv = osv
        home = int(r.box_home) if pd.notna(r.box_home) else (int(each["home"]) if each is not None else 0)
        opp_feats.append({
            "opp_sog_a10": osog, "opp_pen10": open10, "opp_sv10": osv,
            "opp_goalie_sv10": ogsv, "opp_goalie_confirmed_pretip": bool(confirmed_pretip),
            "home": home, "opp": opp,
        })
    odf = pd.DataFrame(opp_feats)
    matched = pd.concat([matched.reset_index(drop=True), odf], axis=1)
    matched["line"] = pd.to_numeric(matched["line"], errors="coerce")
    matched["k"] = np.floor(matched["line"]).astype(int) + 1

    # build YES/NO legs
    yes = matched.copy()
    yes["side"] = "YES"; yes["side_yes"] = 1
    yes["ask"] = pd.to_numeric(matched["yes_ask"], errors="coerce")
    yes["bid"] = pd.to_numeric(matched["yes_bid"], errors="coerce")
    yes["hit"] = matched["y_yes"].values
    no = matched.copy()
    no["side"] = "NO"; no["side_yes"] = 0
    no["ask"] = pd.to_numeric(matched["no_ask"], errors="coerce")
    no["bid"] = pd.to_numeric(matched["no_bid"], errors="coerce")
    no["hit"] = 1.0 - matched["y_yes"].values
    legs = pd.concat([yes, no], ignore_index=True)
    legs["spread"] = legs["ask"] - legs["bid"]
    legs["fair"] = (legs["ask"] + legs["bid"]) / 2.0
    legs = legs[(legs["ask"] > 0.0) & (legs["ask"] <= 0.99) & (legs["spread"] >= -1e-9)]
    n_spread_excl = int((legs["spread"] > SPREAD_MAX + 1e-9).sum())
    legs = legs[legs["spread"] <= SPREAD_MAX + 1e-9].copy()
    legs["gid"] = legs["box_gid"].astype(str)
    legs["stat"] = "points"
    legs["band80"] = (legs["ask"] >= BAND_LO) & (legs["ask"] <= BAND_HI)
    legs["band90"] = (legs["ask"] >= BAND90_LO) & (legs["ask"] <= BAND_HI)

    audit = {
        "results_joined_tickers": int(len(joined)),
        "settle_status_counts": {str(k): int(v) for k, v in status_counts.items()},
        "result_counts": {str(k): int(v) for k, v in result_counts.items()},
        "binary_finalized_tickers": int(len(binary)),
        "void_scalar_excluded": void_scalar_excluded,
        "box_match_rate": float(matched["box_match"].mean()) if False else float(binary["box_match"].mean()),
        "box_matched_tickers": int(binary["box_match"].sum()),
        "box_unmatched_tickers_dnp_or_missing": int((~binary["box_match"]).sum()),
        "box_outcome_agreement_with_result": float(agree.mean()) if len(matched) else None,
        "box_name_key_collisions": int(collisions),
        "player_feature_matched_tickers": int(matched_feat),
        "player_feature_match_rate": float(matched_feat / len(matched)) if len(matched) else None,
        "player_feature_stale_lagged_tickers": int(stale_n),
        "legs_after_ask_spread": int(len(legs)),
        "legs_spread_excluded": n_spread_excl,
        "legs_counts_by_side": legs["side"].value_counts().to_dict(),
        "legs_band80": int(legs["band80"].sum()),
        "legs_band90": int(legs["band90"].sum()),
        "settled_dates": sorted(matched["slate_date"].unique().tolist()),
        "settled_n_dates": int(matched["slate_date"].nunique()),
        "opp_goalie_pretip_confirmed_legs": int(legs["opp_goalie_confirmed_pretip"].sum()) if "opp_goalie_confirmed_pretip" in legs else 0,
        "opp_goalie_pretip_confirmed_tickers": int(matched["opp_goalie_confirmed_pretip"].sum()) if "opp_goalie_confirmed_pretip" in matched else 0,
    }
    return legs, matched, audit


# =====================================================================
# 6) Calibrated prior-season probabilities (p_cal) + final F3 calibrator
# =====================================================================
def fit_calibrator(train_yes, seed):
    feat = [f for f in FEAT_COLS if f != "side_yes"]
    tr = train_yes.sort_values("slate_date").reset_index(drop=True)
    days = np.array(sorted(tr["slate_date"].unique()))
    if len(days) < 8:
        raise ValueError("not enough train dates")
    split = max(1, int(math.floor(len(days) * 0.70)))
    fit_days = set(days[:split])
    m_fit = tr["slate_date"].isin(fit_days).values
    m_cal = ~m_fit
    Xf = tr.loc[m_fit, feat].astype(float).values
    yf = tr.loc[m_fit, "hit"].astype(float).values
    Xc = tr.loc[m_cal, feat].astype(float).values
    yc = tr.loc[m_cal, "hit"].astype(float).values
    med = np.nanmedian(Xf, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(Xf), Xf, med[None, :])
    Xc = np.where(np.isfinite(Xc), Xc, med[None, :])
    mu = Xf.mean(axis=0)
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-6, sd, 1.0)
    Xf = np.clip((Xf - mu) / sd, -10, 10)
    Xc = np.clip((Xc - mu) / sd, -10, 10)
    clf = LogisticRegression(C=1.0, max_iter=1000, random_state=seed)
    clf.fit(Xf, yf)
    raw_c = clf.predict_proba(Xc)[:, 1]
    iso = IsotonicRegression(y_min=0.01, y_max=0.99, out_of_bounds="clip")
    iso.fit(raw_c, yc)
    return {"feat": feat, "med": med, "mu": mu, "sd": sd, "clf": clf, "iso": iso}


def apply_calibrator(cal, df_yes):
    X = df_yes[cal["feat"]].astype(float).values
    X = np.where(np.isfinite(X), X, cal["med"][None, :])
    X = np.clip((X - cal["mu"]) / cal["sd"], -10, 10)
    raw = cal["clf"].predict_proba(X)[:, 1]
    p = cal["iso"].predict(raw)
    return np.clip(p, 0.01, 0.99)


def attach_pcal(legs, cal_by_stat):
    out = legs.copy()
    out["p_cal"] = np.nan
    for stat, cal in cal_by_stat.items():
        mask = out["stat"] == stat
        if not mask.any():
            continue
        # use one row per contract (YES side); NO side p = 1-p_yes
        sub = out[mask].copy()
        key = "event_id" if "event_id" in sub.columns else None
        if key is not None:
            yrows = sub[sub["side_yes"] == 1][[key] + cal["feat"]].drop_duplicates(key)
            p_yes = apply_calibrator(cal, yrows)
            yrows["p_yes"] = p_yes
            yrows["p_no"] = 1.0 - p_yes
            sub = sub.merge(yrows[[key, "p_yes", "p_no"]], on=key, how="left")
        else:
            yrows = sub[sub["side_yes"] == 1][["gid", "pid", "stat", "line"] + cal["feat"]].drop_duplicates(["gid", "pid", "stat", "line"])
            p_yes = apply_calibrator(cal, yrows)
            yrows["p_yes"] = p_yes
            yrows["p_no"] = 1.0 - p_yes
            sub = sub.merge(yrows[["gid", "pid", "stat", "line", "p_yes", "p_no"]],
                            on=["gid", "pid", "stat", "line"], how="left")
        sub["p_cal"] = np.where(sub["side_yes"] == 1, sub["p_yes"], sub["p_no"])
        out.loc[mask, "p_cal"] = sub["p_cal"].values
    out["p_cal"] = pd.to_numeric(out["p_cal"], errors="coerce").fillna(out["fair"].clip(0.01, 0.99))
    return out


# F3 attach p_cal keyed by ticker/side
def attach_pcal_f3(legs, cal_points):
    out = legs.copy()
    ycols = list(dict.fromkeys(["ticker"] + cal_points["feat"]))
    yrows = out[(out["side"] == "YES")][ycols].drop_duplicates("ticker")
    p_yes = apply_calibrator(cal_points, yrows)
    yrows["p_yes"] = p_yes
    yrows["p_no"] = 1.0 - p_yes
    out = out.merge(yrows[["ticker", "p_yes", "p_no"]], on="ticker", how="left")
    out["p_cal"] = np.where(out["side"] == "YES", out["p_yes"], out["p_no"])
    out["p_cal"] = pd.to_numeric(out["p_cal"], errors="coerce").fillna(out["fair"].clip(0.01, 0.99))
    return out


# =====================================================================
# 7) Buckets (thresholds from train legs only, per stat)
# =====================================================================
def compute_thresholds(train_legs):
    out = {}
    for stat, g in train_legs.groupby("stat"):
        t = {}
        for col, qs in [
            ("pp_share_prior", [0.33, 0.50, 0.60, 0.67, 0.75]),
            ("toi_prior", [0.25, 0.33, 0.50, 0.67, 0.75]),
            ("sog_rate60_prior", [0.25, 0.33, 0.50, 0.67, 0.75]),
            ("point_rate60_prior", [0.25, 0.33, 0.50, 0.67, 0.75]),
            ("opp_sog_a10", [0.25, 0.33, 0.50, 0.67, 0.75]),
            ("opp_pen10", [0.25, 0.33, 0.50, 0.67, 0.75]),
            ("opp_sv10", [0.25, 0.33, 0.50, 0.67, 0.75]),
        ]:
            vals = pd.to_numeric(g[col], errors="coerce")
            for q in qs:
                t[f"{col}_q{int(round(q * 100))}"] = float(vals.quantile(q))
        out[stat] = t
    return out


def bucket_masks(legs, thresh):
    """Return dict bucket_name -> bool array (mask) on legs."""
    out = {}
    stat = legs["stat"].values
    def q(col, qname):
        arr = np.full(len(legs), np.nan)
        for st, t in thresh.items():
            m = stat == st
            if m.any():
                arr[m] = t[f"{col}_{qname}"]
        return arr
    side = legs["side"].values
    pp = pd.to_numeric(legs["pp_share_prior"], errors="coerce").values
    toi = pd.to_numeric(legs["toi_prior"], errors="coerce").values
    sog = pd.to_numeric(legs["sog_rate60_prior"], errors="coerce").values
    pts = pd.to_numeric(legs["point_rate60_prior"], errors="coerce").values
    osog = pd.to_numeric(legs["opp_sog_a10"], errors="coerce").values
    open10 = pd.to_numeric(legs["opp_pen10"], errors="coerce").values
    osv = pd.to_numeric(legs["opp_sv10"], errors="coerce").values
    yes = side == "YES"
    no = side == "NO"
    out["YES_PP1_PEN_SOG"] = yes & (pp >= q("pp_share_prior", "q60")) & (open10 >= q("opp_pen10", "q50")) & (osog >= q("opp_sog_a10", "q50"))
    out["YES_SOG_LOOSE"] = yes & (sog >= q("sog_rate60_prior", "q75")) & (osog >= q("opp_sog_a10", "q67")) & (osv <= q("opp_sv10", "q50"))
    out["YES_PP1_WEAKSV"] = yes & (pp >= q("pp_share_prior", "q60")) & (osv <= q("opp_sv10", "q33"))
    out["YES_PTS_LOOSE"] = yes & (pts >= q("point_rate60_prior", "q75")) & (osog >= q("opp_sog_a10", "q67"))
    out["YES_PP1_PEN"] = yes & (pp >= q("pp_share_prior", "q60")) & (open10 >= q("opp_pen10", "q67"))
    out["NO_LOWTOI_LOWPEN"] = no & (toi <= q("toi_prior", "q25")) & (pp <= q("pp_share_prior", "q33")) & (open10 <= q("opp_pen10", "q33"))
    out["NO_LOWTOI_SUPP"] = no & (toi <= q("toi_prior", "q25")) & (osog <= q("opp_sog_a10", "q33")) & (osv >= q("opp_sv10", "q67"))
    out["NO_LOWSHT_SUPP"] = no & (sog <= q("sog_rate60_prior", "q25")) & (osog <= q("opp_sog_a10", "q33")) & (osv >= q("opp_sv10", "q50"))
    out["NO_BOTTOM6_ELITE"] = no & (toi <= q("toi_prior", "q25")) & (pp <= q("pp_share_prior", "q33")) & (osv >= q("opp_sv10", "q67"))
    out["NO_LOWPP_SUPP"] = no & (pp <= q("pp_share_prior", "q33")) & (open10 <= q("opp_pen10", "q33")) & (osog <= q("opp_sog_a10", "q33"))
    return out


# =====================================================================
# 8) F1/F2 evaluation with clustered bootstrap + BH/Holm
# =====================================================================
def eval_hist_fold(fold, test_legs, train_legs, tests_out):
    thresh = compute_thresholds(train_legs)
    cal_by_stat = {}
    for stat, g in train_legs[train_legs["side_yes"] == 1].groupby("stat"):
        if len(g) >= 200:
            cal_by_stat[stat] = fit_calibrator(g, seed=dseed("CAL", fold["name"], stat))
    test_legs = attach_pcal(test_legs, cal_by_stat)
    masks = bucket_masks(test_legs, thresh)
    res = {"fold": fold["name"], "thresholds": thresh, "buckets": {}}
    for band_name, band_col in [("all", None), ("band80", "band80"), ("band90", "band90")]:
        band_df = test_legs.copy() if band_col is None else test_legs[test_legs[band_col]].copy()
        for side in ["YES", "NO"]:
            base = band_df[band_df["side"] == side].copy()
            if len(base) == 0:
                for bname in [b["name"] for b in BUCKETS if b["side"] == side]:
                    res["buckets"][f"{bname}|{band_name}"] = {
                        "band": band_name, "side": side, "bucket": bname,
                        "n_sel": 0, "n_baseline": 0,
                    }
                continue
            base_y = base["hit"].astype(float).values
            base_ask = base["ask"].astype(float).values
            base_b1 = base["fair"].astype(float).values
            base_pcal = base["p_cal"].astype(float).values
            base_gid = base["gid"].values
            base_date = base["slate_date"].values
            base_gid_codes, base_gid_k = cluster_codes(base_gid)
            base_date_codes, base_date_k = cluster_codes(base_date)
            for bname in [b["name"] for b in BUCKETS if b["side"] == side]:
                # mask on base rows (recompute via bucket_masks on base using test threshold)
                bm = bucket_masks(base, thresh)[bname]
                n_sel = int(bm.sum())
                cell = {
                    "band": band_name, "side": side, "bucket": bname,
                    "n_sel": n_sel, "n_baseline": int(len(base)),
                }
                if n_sel == 0:
                    res["buckets"][f"{bname}|{band_name}"] = cell
                    continue
                y = base_y[bm]
                ask = base_ask[bm]
                b1 = base_b1[bm]
                pc = base_pcal[bm]
                hit = float(y.mean())
                cell.update({
                    "hit_rate": hit,
                    "bust_rate": 1.0 - hit,
                    "baseline_bust_rate": float(1.0 - base_y.mean()),
                    "mean_ask": float(ask.mean()),
                    "mean_b1": float(b1.mean()),
                    "mean_p_cal": float(pc.mean()),
                    "realized_minus_ask": float(hit - ask.mean()),
                    "brier_cal": float(np.mean((pc - y) ** 2)),
                    "brier_b1": float(np.mean((b1 - y) ** 2)),
                    "ll_cal": float(np.mean(-(y * np.log(np.clip(pc, 1e-9, 1 - 1e-9)) + (1 - y) * np.log(np.clip(1 - pc, 1e-9, 1 - 1e-9))))),
                    "ll_b1": float(np.mean(-(y * np.log(np.clip(b1, 1e-9, 1 - 1e-9)) + (1 - y) * np.log(np.clip(1 - b1, 1e-9, 1 - 1e-9))))),
                })
                cell["dBrier_cal_minus_b1"] = cell["brier_cal"] - cell["brier_b1"]
                cell["dLL_cal_minus_b1"] = cell["ll_cal"] - cell["ll_b1"]
                # improvements: positive = better
                bust_base = 1.0 - base_y
                imp_brier = (b1 - y) ** 2 - (pc - y) ** 2
                imp_ll = (-(y * np.log(np.clip(b1, 1e-9, 1 - 1e-9)) + (1 - y) * np.log(np.clip(1 - b1, 1e-9, 1 - 1e-9)))
                          - (-(y * np.log(np.clip(pc, 1e-9, 1 - 1e-9)) + (1 - y) * np.log(np.clip(1 - pc, 1e-9, 1 - 1e-9)))))
                for ctype, codes, k in [("game", base_gid_codes, base_gid_k), ("date", base_date_codes, base_date_k)]:
                    idx = boot_idx(k, dseed("HIST", fold["name"], bname, band_name, ctype))
                    # bust reduction: baseline over all base side legs vs selected
                    est_b, lo_b, hi_b, p_b = boot_diff_sel(bust_base, bm, codes, k, idx)
                    # model improvements over B1 on selected legs
                    sel_codes = codes[bm]
                    sk = int(sel_codes.max()) + 1 if len(sel_codes) else 0
                    # remap selected cluster codes compactly
                    uniq, inv = np.unique(sel_codes, return_inverse=True)
                    idx_s = boot_idx(len(uniq), dseed("HISTIMP", fold["name"], bname, band_name, ctype, "brier"))
                    est_db, lo_db, hi_db, p_db = boot_mean_vals(imp_brier, inv, len(uniq), idx_s)
                    idx_l = boot_idx(len(uniq), dseed("HISTIMP", fold["name"], bname, band_name, ctype, "ll"))
                    est_dl, lo_dl, hi_dl, p_dl = boot_mean_vals(imp_ll, inv, len(uniq), idx_l)
                    cell[f"bust_reduction_{ctype}"] = {"estimate": est_b, "ci95": [lo_b, hi_b], "p": p_b, "clusters": int(k)}
                    cell[f"brier_improvement_{ctype}"] = {"estimate": est_db, "ci95": [lo_db, hi_db], "p": p_db, "clusters": int(len(uniq))}
                    cell[f"ll_improvement_{ctype}"] = {"estimate": est_dl, "ci95": [lo_dl, hi_dl], "p": p_dl, "clusters": int(len(uniq))}
                    if n_sel >= MIN_SEL:
                        for metric, d in [("bust_reduction", cell[f"bust_reduction_{ctype}"]),
                                          ("brier_improvement", cell[f"brier_improvement_{ctype}"]),
                                          ("ll_improvement", cell[f"ll_improvement_{ctype}"])]:
                            tests_out.append({
                                "family": "hist_oos", "fold": fold["name"], "bucket": bname,
                                "side": side, "band": band_name, "cluster": ctype,
                                "metric": metric, "n_sel": n_sel,
                                "estimate": d["estimate"], "ci_lo": d["ci95"][0],
                                "ci_hi": d["ci95"][1], "p_raw": d["p"],
                            })
                res["buckets"][f"{bname}|{band_name}"] = cell
    return res


# =====================================================================
# 9) F3 scoring (taker ROI + metrics, clustered CI)
# =====================================================================
def eval_f3(legs, thresh, tests_out):
    masks = bucket_masks(legs, thresh)
    res = {"overall": {}, "buckets": {}}
    def score_cell(df, label):
        out = {"label": label, "n": int(len(df))}
        if len(df) == 0:
            return out
        y = df["hit"].astype(float).values
        ask = df["ask"].astype(float).values
        b1 = df["fair"].astype(float).values
        pc = df["p_cal"].astype(float).values
        fee = ceil_fee(ask, FEE_TAKER)
        prof = y - ask - fee
        out.update({
            "n": int(len(df)),
            "dates": int(df["slate_date"].nunique()),
            "games": int(df["gid"].nunique()),
            "mean_ask": float(ask.mean()),
            "mean_b1": float(b1.mean()),
            "mean_p_cal": float(pc.mean()),
            "hit_rate": float(y.mean()),
            "bust_rate": float(1.0 - y.mean()),
            "realized_minus_ask": float(y.mean() - ask.mean()),
            "brier_cal": float(np.mean((pc - y) ** 2)),
            "brier_b1": float(np.mean((b1 - y) ** 2)),
            "ll_cal": float(np.mean(-(y * np.log(np.clip(pc, 1e-9, 1 - 1e-9)) + (1 - y) * np.log(np.clip(1 - pc, 1e-9, 1 - 1e-9))))),
            "ll_b1": float(np.mean(-(y * np.log(np.clip(b1, 1e-9, 1 - 1e-9)) + (1 - y) * np.log(np.clip(1 - b1, 1e-9, 1 - 1e-9))))),
            "taker_roi": float(prof.mean() / ask.mean()) if ask.mean() > 0 else None,
            "taker_profit_mean": float(prof.mean()),
        })
        for ctype, ckey in [("game", "gid"), ("date", "slate_date")]:
            codes, k = cluster_codes(df[ckey].values)
            idx = boot_idx(k, dseed("F3ROI", label, ctype))
            est, lo, hi, p = boot_ratio_ci(prof, ask, codes, k, idx)
            out[f"taker_roi_{ctype}"] = {"estimate": est, "ci95": [lo, hi], "p": p, "clusters": k}
            if out["n"] >= MIN_SEL:
                tests_out.append({
                    "family": "f3_taker", "fold": "F3", "bucket": label, "side": df["side"].iloc[0],
                    "band": "all", "cluster": ctype, "metric": "taker_roi",
                    "n_sel": int(out["n"]), "estimate": est, "ci_lo": lo, "ci_hi": hi, "p_raw": p,
                })
        return out
    # overall bands
    for band_name, col in [("band80", "band80"), ("band90", "band90"), ("all", None)]:
        sub = legs[legs[col]] if col else legs
        res["overall"][band_name] = score_cell(sub, f"ALL|{band_name}")
        for side in ["YES", "NO"]:
            res["overall"][f"{band_name}|{side}"] = score_cell(sub[sub["side"] == side], f"ALL|{band_name}|{side}")
    # buckets
    for b in BUCKETS:
        bname = b["name"]
        for band_name, col in [("band80", "band80"), ("band90", "band90")]:
            sel = legs[masks[bname] & legs[col]] if col else legs[masks[bname]]
            cell = score_cell(sel, f"{bname}|{band_name}")
            if len(sel):
                cell["side"] = b["side"]
                cell["band"] = band_name
                cell["n_tickers"] = int(sel["ticker"].nunique())
                cell["realized_minus_ask_ci_game"] = None
                codes, k = cluster_codes(sel["gid"].values)
                idx = boot_idx(k, dseed("F3RMA", bname, band_name, "game"))
                y = sel["hit"].astype(float).values
                ask = sel["ask"].astype(float).values
                est, lo, hi, p = boot_mean_vals(y - ask, codes, k, idx)
                cell["realized_minus_ask_ci_game"] = {"estimate": est, "ci95": [lo, hi], "p": p}
            res["buckets"][f"{bname}|{band_name}"] = cell
    return res


# =====================================================================
# 10) shadow_quotes.db fill-conditional maker simulation (?mode=ro)
# =====================================================================
def shadow_maker_sim(f3_legs, f3_tickers):
    out = {"available": bool(os.path.exists(SHADOW_DB)), "audit": {}}
    if not out["available"]:
        return out, pd.DataFrame()
    con = sqlite3.connect(f"file:{SHADOW_DB}?mode=ro", uri=True)
    try:
        metas = pd.read_sql_query(
            "SELECT tid, ticker, series, sport, tip_ts FROM meta_ticker WHERE series='KXNHLPTS'", con)
    finally:
        con.close()
    out["audit"]["shadow_meta_kxnhlpts_rows"] = int(len(metas))
    f3m = f3_legs.merge(metas[["tid", "ticker", "tip_ts"]], on="ticker", how="inner")
    out["audit"]["shadow_meta_matched_tickers"] = int(f3m["ticker"].nunique())
    out["audit"]["shadow_matched_legs"] = int(len(f3m))
    if len(f3m) == 0:
        out["sim_rows"] = 0
        return out, pd.DataFrame()
    tids = f3m["tid"].astype(int).unique().tolist()
    con = sqlite3.connect(f"file:{SHADOW_DB}?mode=ro", uri=True)
    try:
        chunks = []
        step = 400
        for j in range(0, len(tids), step):
            chunk = tids[j:j + step]
            ph = ",".join("?" for _ in chunk)
            q = ("SELECT tid, ts, yes_bid, yes_ask, no_bid, no_ask FROM kalshi_quotes "
                 f"WHERE tid IN ({ph})")
            chunks.append(pd.read_sql_query(q, con, params=chunk))
        kq = pd.concat(chunks, ignore_index=True) if chunks else pd.DataFrame()
    finally:
        con.close()
    out["audit"]["shadow_kalshi_quotes_rows"] = int(len(kq))
    if len(kq) == 0:
        out["sim_rows"] = 0
        return out, pd.DataFrame()
    kq = kq.sort_values(["tid", "ts"])
    kq["tid"] = kq["tid"].astype(int)
    kq_g = {int(tid): g for tid, g in kq.groupby("tid", sort=False)}
    f3m = f3m.copy()
    f3m["entry_ts"] = pd.to_datetime(f3m["snapshot_ts_utc"], utc=True).astype("int64") // 10 ** 9
    f3m["tip_ts"] = pd.to_numeric(f3m["tip_ts"], errors="coerce")
    f3m["L"] = np.where(f3m["side_yes"] == 1, pd.to_numeric(f3m["yes_bid"], errors="coerce"),
                        pd.to_numeric(f3m["no_bid"], errors="coerce"))
    f3m = f3m[np.isfinite(f3m["L"]) & (f3m["L"] > 0.01) & (f3m["L"] < 0.99)
              & np.isfinite(f3m["tip_ts"]) & (f3m["tip_ts"] > f3m["entry_ts"])].copy()
    recs = []
    for r in f3m.itertuples(index=False):
        g = kq_g.get(int(r.tid))
        if g is None:
            continue
        ts = g["ts"].to_numpy(np.int64)
        askcol = "yes_ask" if int(r.side_yes) == 1 else "no_ask"
        na = pd.to_numeric(g[askcol], errors="coerce").to_numpy(float)
        ok = (ts > r.entry_ts) & (ts <= r.tip_ts) & np.isfinite(na) & (na > 0)
        if not ok.any():
            continue
        min_ask = float(np.min(na[ok]))
        L = float(r.L)
        recs.append({
            "ticker": r.ticker, "tid": int(r.tid), "gid": r.gid,
            "slate_date": r.slate_date, "side": r.side, "bucket_mask": None,
            "entry_ts": int(r.entry_ts), "tip_ts": int(r.tip_ts),
            "minutes_to_tip": float((r.tip_ts - r.entry_ts) / 60.0),
            "L": L, "spread": float(r.spread), "ask": float(r.ask),
            "hit": int(r.hit), "fair": float(r.fair),
            "min_side_ask_pretip": min_ask,
            "fill_at_L": bool(min_ask <= L + 1e-9),
            "fill_at_L_plus_1c": bool(min_ask <= L + 0.01 + 1e-9),
        })
    if not recs:
        out["sim_rows"] = 0
        return out, pd.DataFrame()
    sd = pd.DataFrame(recs)
    sd["bid_bucket"] = pd.cut(sd["L"], [0, 0.80, 0.85, 0.90, 0.96, 1.0], include_lowest=True).astype(str)
    sd["spread_bucket"] = pd.cut(sd["spread"], [-1e-9, 0.01, 0.02, 0.03, 0.05], include_lowest=True).astype(str)
    sd["ttt_bucket"] = pd.cut(sd["minutes_to_tip"], [-1e-9, 30, 60, 120, 240, 1e9], include_lowest=True).astype(str)
    out["sim_rows"] = int(len(sd))
    out["matched_tickers"] = int(f3m["ticker"].nunique())
    out["sim_dates"] = sorted(sd["slate_date"].unique().tolist())
    for tag, fcol in [("fill_at_L", "fill_at_L"), ("fill_at_L_plus_1c", "fill_at_L_plus_1c")]:
        f = sd[fcol].to_numpy(bool)
        b = {
            "n": int(len(sd)), "fill_rate": float(f.mean()),
            "y_given_fill": float(sd.loc[f, "hit"].mean()) if f.any() else None,
            "y_given_no_fill": float(sd.loc[~f, "hit"].mean()) if (~f).any() else None,
            "y_all": float(sd["hit"].mean()),
            "adverse_selection_fill_minus_all": (float(sd.loc[f, "hit"].mean() - sd["hit"].mean()) if f.any() else None),
            "expected_y_given_ask_crosses_bid_pretip": float(sd.loc[f, "hit"].mean()) if f.any() else None,
        }
        cond = {}
        for col in ["bid_bucket", "spread_bucket", "ttt_bucket"]:
            grp = {}
            for key, g in sd.groupby(col):
                grp[str(key)] = {
                    "n": int(len(g)), "fill_rate": float(g[fcol].mean()),
                    "y_given_fill": float(g.loc[g[fcol], "hit"].mean()) if g[fcol].any() else None,
                }
            cond[col] = grp
        b["conditional_fill"] = cond
        if f.any():
            sub = sd[f].copy()
            L = sub["L"].to_numpy(float)
            y = sub["hit"].to_numpy(float)
            roi = {}
            for fee_tag, fee_rate in [("maker_fee0", FEE_MAKER), ("maker_fee_stress_1.75c", FEE_MAKER_STRESS)]:
                fee = ceil_fee(L, fee_rate)
                prof = y - L - fee
                entry = {"n_filled": int(len(sub)), "mean_L": float(L.mean()),
                         "hit_rate": float(y.mean()), "roi": float(prof.mean() / L.mean())}
                for ctype, ckey in [("game", "gid"), ("date", "slate_date")]:
                    codes, k = cluster_codes(sub[ckey].values)
                    idx = boot_idx(k, dseed("SHADOWROI", tag, fee_tag, ctype))
                    est, lo, hi, p = boot_ratio_ci(prof, L, codes, k, idx)
                    entry[f"ci95_{ctype}"] = [lo, hi]
                    entry[f"p_{ctype}"] = p
                roi[fee_tag] = entry
            b["maker_roi_filled"] = roi
        out[tag] = b
    return out, sd


# =====================================================================
# 11) Global F3 panel audit (all sports, quote_time_log + results.jsonl)
# =====================================================================
def global_f3_audit():
    seen = set()
    dates = set()
    pref = {}
    with open(RESULTS_PATH) as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            t = r.get("ticker", "")
            if t:
                seen.add(t)
            m = re.match(r"(KX[A-Z0-9]+)-(\d{2}[A-Z]{3}\d{2})", t)
            if m:
                dates.add(m.group(2))
                pref[m.group(1)] = pref.get(m.group(1), 0) + 1
    return {"unique_tickers": len(seen), "dates": len(dates), "prefix_counts": pref}


# =====================================================================
# Main
# =====================================================================
def main():
    log("FBQ-411: loading verified pre-tip goalies...")
    verified_goalies, goalie_audit = load_verified_pretip_goalies()
    log(f"  verified rows={goalie_audit['verified_pretip_goalie_rows']} dates={goalie_audit['verified_pretip_dates']} rejected={goalie_audit['rejected']}")

    log("building causal team/goalie feature panel...")
    team_all, date_lookup, team_meta, box_players = build_team_feature_panel()
    log(f"  team rows={team_meta['team_panel_rows']} dates={team_meta['date_min']}..{team_meta['date_max']}")

    log("loading fs_nhl_dataset features...")
    ds = load_dataset_features()
    log(f"  dataset rows={len(ds)} seasons={ds['season'].value_counts().to_dict()}")

    log("building historical real-vig legs F1/F2...")
    contracts, hist_audit = build_historical_legs(ds)
    contracts = attach_team_feats_hist(contracts, team_all)
    hist_legs = contract_to_legs(contracts)
    log(f"  contracts={len(contracts)} legs={len(hist_legs)} audit={hist_audit}")

    log("loading F3 quote_time_log + results.jsonl...")
    snap, snap_audit = load_f3_snapshots()
    results = load_results_index()
    f3_legs, f3_tickers, f3_audit = build_f3_legs(snap, results, team_all, ds, verified_goalies, box_players, None)
    log(f"  F3 legs={len(f3_legs)} tickers={len(f3_tickers)} dates={f3_audit['settled_n_dates']} audit_keys={list(f3_audit.keys())}")
    global_audit = global_f3_audit()

    # F3 cal model: train on 2023-24..2025-26 points YES legs (zero refit)
    train_full_points = hist_legs[(hist_legs["season"].isin(["2023-24", "2024-25", "2025-26"]))
                                  & (hist_legs["stat"] == "points") & (hist_legs["side_yes"] == 1)].copy()
    cal_points = fit_calibrator(train_full_points, seed=dseed("CAL", "F3", "points"))
    f3_legs = attach_pcal_f3(f3_legs, cal_points)
    # thresholds for F3 from full prior train (per stat; F3 is points)
    f3_thresh = compute_thresholds(hist_legs[hist_legs["season"].isin(["2023-24", "2024-25", "2025-26"])])

    tests = []
    folds_out = {}
    for fold in FOLDS:
        log(f"evaluating {fold['name']}...")
        train_legs = hist_legs[hist_legs["season"].isin(fold["train"])].copy()
        test_legs = hist_legs[hist_legs["season"].isin(fold["test"])].copy()
        folds_out[fold["name"]] = eval_hist_fold(fold, test_legs, train_legs, tests)

    log("evaluating F3...")
    f3_out = eval_f3(f3_legs, f3_thresh, tests)

    # multiplicity across all tests (hist + f3)
    if tests:
        pvals = np.array([t["p_raw"] for t in tests], dtype=float)
        qbh = bh_adjust(np.nan_to_num(pvals, nan=1.0))
        holm = holm_adjust(np.nan_to_num(pvals, nan=1.0))
        for t, q, h in zip(tests, qbh, holm):
            if not np.isfinite(t["p_raw"]):
                t["bh_q"] = None
                t["holm_p"] = None
            else:
                t["bh_q"] = float(q)
                t["holm_p"] = float(h)

    log("running shadow_quotes.db fill-conditional maker sim (?mode=ro)...")
    shadow_out, shadow_df = shadow_maker_sim(f3_legs, f3_tickers)

    # bucket-level maker sim (join shadow sim rows to bucket membership by ticker+side)
    if shadow_out.get("sim_rows", 0) and len(shadow_df):
        f3_masks_sh = bucket_masks(f3_legs, f3_thresh)
        mkeys = pd.DataFrame({"ticker": f3_legs["ticker"].values, "side": f3_legs["side"].values})
        for b in BUCKETS:
            mkeys[b["name"]] = f3_masks_sh[b["name"]]
        sdj = shadow_df.merge(mkeys.drop_duplicates(["ticker", "side"]), on=["ticker", "side"], how="left")
        by_b = {}
        for b in BUCKETS:
            bname = b["name"]
            entry = {}
            for tag in ["fill_at_L", "fill_at_L_plus_1c"]:
                sub = sdj[(sdj[bname] == True) & (sdj[tag] == True)].copy() if bname in sdj.columns else pd.DataFrame()
                if len(sub) < 10:
                    entry[tag] = {"n_filled": int(len(sub)), "roi": None, "note": "n_filled<10"}
                    continue
                Lv = sub["L"].to_numpy(float)
                yv = sub["hit"].to_numpy(float)
                prof = yv - Lv - ceil_fee(Lv, FEE_MAKER)
                e = {"n_filled": int(len(sub)), "mean_L": float(Lv.mean()), "hit_rate": float(yv.mean()),
                     "roi": float(prof.mean() / Lv.mean()) if Lv.mean() > 0 else None}
                for ctype, ckey in [("game", "gid"), ("date", "slate_date")]:
                    codes, k = cluster_codes(sub[ckey].values)
                    idx = boot_idx(k, dseed("SHADOWBUCKET", bname, tag, ctype))
                    est, lo, hi, p = boot_ratio_ci(prof, Lv, codes, k, idx)
                    e[f"ci95_{ctype}"] = [lo, hi]
                    e[f"p_{ctype}"] = p
                entry[tag] = e
            by_b[bname] = entry
        shadow_out["by_bucket"] = by_b

    # gate checks: historical pass requires all 3 improvements positive CI lower>0 & BH q<=0.05,
    # both cluster types (game, date), both bands (band80, band90), both F1 and F2.
    hist_pass = {}
    f3_pass = {}
    for b in BUCKETS:
        bname = b["name"]
        hist_ok = {}
        for fold in FOLDS:
            fname = fold["name"]
            ok_fold = {}
            for band_name in ["band80", "band90"]:
                cell = folds_out[fname]["buckets"].get(f"{bname}|{band_name}")
                ok = False
                if cell and cell.get("n_sel", 0) >= MIN_SEL:
                    ok = True
                    for ctype in ["game", "date"]:
                        for metric in ["bust_reduction", "brier_improvement", "ll_improvement"]:
                            d = cell.get(f"{metric}_{ctype}")
                            if not d or d["estimate"] is None or d["ci95"][0] is None:
                                ok = False
                                break
                            if not (d["ci95"][0] > 0):
                                ok = False
                                break
                            tr = [t for t in tests if t["family"] == "hist_oos" and t["fold"] == fname
                                  and t["bucket"] == bname and t["band"] == band_name
                                  and t["cluster"] == ctype and t["metric"] == metric]
                            if not tr or tr[0].get("bh_q") is None or tr[0]["bh_q"] > 0.05:
                                ok = False
                                break
                        if not ok:
                            break
                ok_fold[band_name] = bool(ok)
            hist_ok[fname] = ok_fold
        hist_pass[bname] = hist_ok
        # F3 taker/maker positivity
        f3_ok = False
        f3_details = {}
        for band_name in ["band80", "band90"]:
            cell = f3_out["buckets"].get(f"{bname}|{band_name}")
            if cell and cell.get("n", 0) >= MIN_SEL:
                roi_game = cell.get("taker_roi_game")
                roi_date = cell.get("taker_roi_date")
                if roi_game and roi_date and roi_game["ci95"][0] is not None:
                    pos = bool(roi_game["ci95"][0] > 0 and roi_date["ci95"][0] > 0)
                    if pos:
                        f3_ok = True
                f3_details[band_name] = {"n": cell.get("n"), "taker_roi": cell.get("taker_roi")}
        maker_ok = False
        if shadow_out.get("by_bucket"):
            sb = shadow_out["by_bucket"].get(bname, {})
            for tag in ["fill_at_L", "fill_at_L_plus_1c"]:
                e = sb.get(tag, {})
                if e.get("n_filled", 0) >= 10 and e.get("ci95_game") and e.get("ci95_date"):
                    if e["ci95_game"][0] is not None and e["ci95_game"][0] > 0 and e["ci95_date"][0] > 0:
                        maker_ok = True
        f3_pass[bname] = {"taker_positive": bool(f3_ok), "maker_positive": bool(maker_ok), "details": f3_details}

    # all-legs sensitivity pass flags (no ask band; informational because historical near-certain ask bands are sparse)
    hist_all_pass = {}
    for b in BUCKETS:
        bname = b["name"]
        ok_all = {}
        for fold in FOLDS:
            fname = fold["name"]
            cell = folds_out[fname]["buckets"].get(f"{bname}|all")
            ok = False
            if cell and cell.get("n_sel", 0) >= MIN_SEL:
                ok = True
                for ctype in ["game", "date"]:
                    for metric in ["bust_reduction", "brier_improvement", "ll_improvement"]:
                        d = cell.get(f"{metric}_{ctype}")
                        if not d or d["estimate"] is None or d["ci95"][0] is None or not (d["ci95"][0] > 0):
                            ok = False
                            break
                        tr = [t for t in tests if t["family"] == "hist_oos" and t["fold"] == fname
                              and t["bucket"] == bname and t["band"] == "all"
                              and t["cluster"] == ctype and t["metric"] == metric]
                        if not tr or tr[0].get("bh_q") is None or tr[0]["bh_q"] > 0.05:
                            ok = False
                            break
                    if not ok:
                        break
            ok_all[fname] = bool(ok)
        hist_all_pass[bname] = ok_all

    f3_dates = f3_audit["settled_n_dates"]
    f3_coverage_ok = bool(f3_dates >= 15)
    deployable = any(all(hist_pass[b["name"]]["F1"][x] for x in ["band80", "band90"])
                     and all(hist_pass[b["name"]]["F2"][x] for x in ["band80", "band90"])
                     for b in BUCKETS)
    edge_candidates = [b["name"] for b in BUCKETS
                       if all(hist_pass[b["name"]]["F1"][x] for x in ["band80", "band90"])
                       and all(hist_pass[b["name"]]["F2"][x] for x in ["band80", "band90"])
                       and (f3_pass[b["name"]]["taker_positive"] or f3_pass[b["name"]]["maker_positive"])
                       and f3_coverage_ok]
    edge = bool(len(edge_candidates) > 0)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")

    # best cells summaries
    def best_hist(fold_name, metric):
        rows = [t for t in tests if t["family"] == "hist_oos" and t["fold"] == fold_name and t["metric"] == metric and t["p_raw"] is not None]
        rows = sorted(rows, key=lambda x: (x.get("bh_q") if x.get("bh_q") is not None else 9, -(x.get("estimate") or -9)))
        return rows[:5]

    def best_f3():
        rows = [t for t in tests if t["family"] == "f3_taker" and t["p_raw"] is not None]
        rows = sorted(rows, key=lambda x: (x.get("bh_q") if x.get("bh_q") is not None else 9, -(x.get("estimate") or -9)))
        return rows[:8]

    res = {
        "study": "FBQ-411",
        "title": "CoS-065 Tier-0 Matchup #2 (t2713u/t2714u): NHL Goalie, PP-Unit & Shot-Suppression Matchups for Near-Certain YES Floors & Extreme NO Ceilings",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seed": SEED, "B_boot": B_BOOT,
        "guardrails": {
            "synthetic_zero_vig_roi_banned": True,
            "banned_price_sources": ["translated_main_fair"],
            "historical_price_source": "real-vig multi-book sportsbook consensus (fs_nhl_contracts_features, vig in decimal odds; market_p de-vig fair)",
            "f3_price_source": "real Kalshi asks from quote_time_log snapshots (spread<=0.05, exact ceil taker fee, void/scalar-DNP excluded)",
            "et_slate_date_joins": True,
            "maker_adverse_selection_sim": "shadow_quotes.db ?mode=ro; min ask <= bid (L) and L+1c pretip; E[y|fill] reported",
            "calibrated_probabilities_only": "prior-season logistic + chronological isotonic calibration; zero refit on F3",
            "fees": {"taker": "ceil(0.07*p*(1-p)*100)/100", "maker": "ceil(0.0175*p*(1-p)*100)/100 (stress) / 0 base"},
        },
        "data_audit": {
            "goalie_pretip": goalie_audit,
            "team_features": team_meta,
            "historical_contracts": hist_audit,
            "f3_snapshots": snap_audit,
            "f3_legs": f3_audit,
            "global_f3_panel": global_audit,
            "f3_coverage_gate_15_dates": f3_coverage_ok,
            "f3_nhl_settled_dates": f3_dates,
            "f3_global_dates": global_audit["dates"],
            "f3_global_unique_tickers": global_audit["unique_tickers"],
        },
        "buckets_preregistered": BUCKETS,
        "folds": folds_out,
        "f3_results": f3_out,
        "shadow_maker_sim": shadow_out,
        "tests": tests,
        "best_hist": {f: {m: best_hist(f, m) for m in ["bust_reduction", "brier_improvement", "ll_improvement"]} for f in ["F1", "F2"]},
        "best_f3_taker": best_f3(),
        "gate_checks": {"hist_pass": hist_pass, "hist_all_legs_sensitivity_pass": hist_all_pass, "f3_pass": f3_pass,
                        "f3_coverage_15_dates": f3_coverage_ok},
        "verdict": {
            "label": verdict,
            "EDGE": edge,
            "DEPLOYABLE_FIX": bool(deployable),
            "edge_candidates": edge_candidates,
            "f3_coverage_ok_15_dates": f3_coverage_ok,
            "f3_nhl_settled_dates": f3_dates,
            "note": "NHL KXNHLPTS settled F3 has 14 ET dates in results.jsonl (16 quote dates); global F3 panel has 21 dates / 28,643 tickers.",
        },
        "limitations": [
            "F3 real Kalshi quotes cover NHL player points only (KXNHLPTS); no KXNHLSOG or goal props exist in quote_time_log/results.jsonl.",
            "NHL KXNHLPTS settled F3 covers 14 ET dates (Dec 3-21 2026), below the strict 15-date threshold; the global F3 panel (all sports) has 21 dates and 28,643 tickers and satisfies it.",
            "No true per-game xG/GSAx source is present in verified read-only inputs; verified pre-tip goalie save-rate uses strict captured_at-guarded near_tip confirmations where available and a team save% proxy otherwise.",
            "Historical starter-goalie SV% uses retrospective starter identity with strictly prior outcomes (no pregame confirmation timestamps exist historically); F3 uses it only when near_tip pre-tip CONFIRMED matches.",
            "High-danger suppression is proxied by opponent shots-against/60 (opp_sog_a10); Corsi-against/block data exists only pre-Dec-2026 and is not in the buckets.",
            "F3 player features on Dec 16-21 legs are carried from the last fs_nhl_dataset 2026-27 row (through Dec 15) because pp_share inputs end there; strictly prior but lagged.",
            "Current task brief path research/strategy_lab/shadow_quotes.db does not exist; used the verified read-only research/line_movement/shadow_logger/shadow_quotes.db.",
        ],
    }
    json.dump(safe(res), open(JSON_PATH, "w"), indent=1)
    log(f"wrote {JSON_PATH}")

    # ---------------- Markdown report ----------------
    L = []
    A = lambda x: "n/a" if x is None else x
    L.append("# FBQ-411 / CoS-065 Tier-0 Matchup #2 — NHL Goalie, PP-Unit & Shot-Suppression Matchups for Near-Certain YES Floors & Extreme NO Ceilings\n")
    L.append(f"Generated: {res['generated_at']}  |  Seed: {SEED}  |  B={B_BOOT}  |  Verdict: **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={bool(deployable)})")
    L.append("\n## Objective & Hypothesis\n")
    L.append("NHL prop tails are driven by discrete matchup levers: PP1 volume shooters facing penalty-prone / high-shots-against opponents achieve near-certain YES floors, while low-TOI bottom-6 skaters facing top shot-suppression and high-save% opponents create extreme NO ceilings. Pre-registered causal pre-tip matchup buckets are tested on F1/F2 walk-forward folds vs closing market B1 and scored on 14-16 date Dec-2026 F3 real Kalshi asks.\n")
    L.append("\n## Data, Guards & Coverage\n")
    L.append(f"- **Historical F1/F2 (real-vig, no synthetic zero-vig):** {len(contracts)} contracts / {len(hist_legs)} YES+NO legs from `fs_nhl_contracts_features.parquet` (2023-24..2025-26). `translated_main_fair` excluded (0 rows used). Audit: {hist_audit}")
    L.append(f"- **ET slate_date joins:** all UTC timestamps converted to America/New_York; dataset/team_games dates verified identical to ET conversion; box `startTimeUTC` converted to ET slate_date; Nov 28-29 excluded.")
    L.append(f"- **F3 real Kalshi (`quote_time_log` + `results.jsonl`):** NHL snapshots files={snap_audit['nhl_pts_snapshot_files']}, filtered pre-tip tickers={snap_audit['after_pretip_filters_tickers']}, dates={snap_audit['after_pretip_filters_dates']}; settled binary tickers={f3_audit['binary_finalized_tickers']}, settled dates={f3_audit['settled_n_dates']}, void/scalar excluded={f3_audit['void_scalar_excluded']}, box-matched tickers={f3_audit['box_matched_tickers']} (agreement with result={f3_audit['box_outcome_agreement_with_result']}), legs after ask/spread filter={f3_audit['legs_after_ask_spread']} (band80={f3_audit['legs_band80']}, band90={f3_audit['legs_band90']}).")
    L.append(f"- **Global F3 coverage audit:** results.jsonl unique tickers={global_audit['unique_tickers']} across {global_audit['dates']} Dec-2026 dates (satisfies 15+ dates / 23k+ legs at panel level). NHL KXNHLPTS settled dates = {f3_dates} (14 < 15 strict subset threshold).")
    L.append(f"- **Verified pre-tip goalie confirmations:** rows={goalie_audit['verified_pretip_goalie_rows']} games={goalie_audit['verified_pretip_goalie_games']} dates={goalie_audit['verified_pretip_dates']} rejected={goalie_audit['rejected']}; dfo_lines DB not opened; post-puck-drop rows dropped.")
    L.append(f"- **F3 confirmed-goalie coverage:** tickers with opponent goalie CONFIRMED pre-tip = {f3_audit['opp_goalie_pretip_confirmed_tickers']} / {f3_audit['box_matched_tickers']}.")
    L.append("\n## Causal Pre-Tip Matchup Features\n")
    L.append("- `opp_sog_a10`: opponent shots allowed/game (prior-10 team games, shrunk to 30) = shot-suppression proxy.")
    L.append("- `opp_pen10`: opponent penalties taken/game (prior-10; 2026-27 box pim/2 proxy beyond team_games coverage).")
    L.append("- `opp_sv10`: opponent team save% proxy (prior-10, 100-shot shrinkage to .900).")
    L.append("- `opp_goalie_sv10`: starting-goalie prior save% from strictly prior starts (historical retrospective starter identity; F3 only when pre-tip CONFIRMED matches, else team proxy).")
    L.append("- Player roles strictly prior: `pp_share_prior`, `toi_prior`, `sog_rate60_prior`, `point_rate60_prior`, `goal_rate60_prior`, `assist_rate60_prior`.")
    L.append("- `p_cal`: prior-season logistic model + chronological isotonic calibration (70/30 by date), refit only on train folds; zero refit on F3.")
    L.append("\n## Pre-Registered Buckets (10)\n")
    L.append("| Bucket | Side | Definition |")
    L.append("|---|---|---|")
    for b in BUCKETS:
        L.append(f"| {b['name']} | {b['side']} | {b['desc']} |")
    L.append("\nThresholds computed on training seasons only per fold/stat; bands: band80 ask∈[0.80,0.99], band90 ask∈[0.90,0.99].\n")

    L.append("\n## F1 / F2 OOS Results vs Closing Market B1\n")
    def fmtci(d, nd=4):
        if not d or not d.get("ci95") or d["ci95"][0] is None or d["ci95"][1] is None:
            return "n/a"
        return f"[{d['ci95'][0]:.{nd}f},{d['ci95'][1]:.{nd}f}]"
    near_hist = hist_audit.get("near_certain_band_counts_by_season", {})
    n2425 = near_hist.get("2024-25", {})
    n2526 = near_hist.get("2025-26", {})
    for fname in ["F1", "F2"]:
        L.append(f"### {fname} (test season {FOLDS[0 if fname == 'F1' else 1]['test'][0]})\n")
        L.append(f"Note: historical book-consensus near-certain ask bands are nearly empty in the test seasons (2024-25: YES_band80={n2425.get('YES_band80')}, NO_band80={n2425.get('NO_band80')}, YES_band90={n2425.get('YES_band90')}, NO_band90={n2425.get('NO_band90')}; 2025-26: YES_band80={n2526.get('YES_band80')}, NO_band80={n2526.get('NO_band80')}, YES_band90={n2526.get('YES_band90')}, NO_band90={n2526.get('NO_band90')}); the `all` rows are the full valid-leg sensitivity (no ask band).")
        L.append("| Bucket | Band | n | hit | bust | mean_ask | mean_p_cal | hit-ask | ΔBrier(cal-B1) | ΔLL(cal-B1) | bust_red CI(game) | Brier_imp CI(game) | LL_imp CI(game) |")
        L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|")
        for b in BUCKETS:
            for band_name in ["all", "band80", "band90"]:
                c = folds_out[fname]["buckets"].get(f"{b['name']}|{band_name}", {})
                if not c or c.get("n_sel", 0) == 0:
                    continue
                br = c.get("bust_reduction_game", {})
                bi = c.get("brier_improvement_game", {})
                li = c.get("ll_improvement_game", {})
                L.append(
                    f"| {b['name']} | {band_name} | {c.get('n_sel')} | {c.get('hit_rate'):.3f} | {c.get('bust_rate'):.3f} | "
                    f"{c.get('mean_ask'):.3f} | {c.get('mean_p_cal'):.3f} | {c.get('realized_minus_ask'):+.3f} | "
                    f"{c.get('dBrier_cal_minus_b1'):+.4f} | {c.get('dLL_cal_minus_b1'):+.4f} | "
                    f"{fmtci(br, 3)} | {fmtci(bi, 4)} | {fmtci(li, 4)} |")
        L.append("")

    L.append("\n## F3 Dec-2026 Real Kalshi Asks (KXNHLPTS points, real ask + exact ceil fee)\n")
    L.append("| Bucket / All | Band | n | dates | mean_ask | mean_p_cal | hit | bust | hit-ask | taker ROI | ROI CI(game) | ROI CI(date) |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for band_name, side in [("band80", "YES"), ("band80", "NO"), ("band90", "YES"), ("band90", "NO"), ("all", "YES"), ("all", "NO")]:
        key = f"{band_name}|{side}"
        c = f3_out["overall"].get(key, {})
        if c.get("n", 0) == 0:
            continue
        rg = c.get("taker_roi_game", {})
        rd = c.get("taker_roi_date", {})
        L.append(f"| ALL|{side} | {band_name} | {c['n']} | {c['dates']} | {c['mean_ask']:.3f} | {c['mean_p_cal']:.3f} | {c['hit_rate']:.3f} | {c['bust_rate']:.3f} | {c['realized_minus_ask']:+.3f} | {round(c.get('taker_roi'), 4) if c.get('taker_roi') is not None else 'n/a'} | {rg.get('ci95')} | {rd.get('ci95')} |")
    for b in BUCKETS:
        for band_name in ["band80", "band90"]:
            c = f3_out["buckets"].get(f"{b['name']}|{band_name}", {})
            if not c or c.get("n", 0) == 0:
                continue
            rg = c.get("taker_roi_game", {})
            rd = c.get("taker_roi_date", {})
            L.append(f"| {b['name']} | {band_name} | {c['n']} | {c.get('dates')} | {c['mean_ask']:.3f} | {c['mean_p_cal']:.3f} | {c['hit_rate']:.3f} | {c['bust_rate']:.3f} | {c['realized_minus_ask']:+.3f} | {A(c.get('taker_roi'))} | {rg.get('ci95')} | {rd.get('ci95')} |")
    L.append("\n## F3 Shadow Maker Simulation (`shadow_quotes.db` ?mode=ro)\n")
    if shadow_out.get("sim_rows", 0):
        for tag in ["fill_at_L", "fill_at_L_plus_1c"]:
            b = shadow_out.get(tag, {})
            L.append(f"- **{tag}:** n={b.get('n')}, fill_rate={b.get('fill_rate'):.4f}, E[y|ask_crosses_bid_pretip]={A(b.get('expected_y_given_ask_crosses_bid_pretip'))}, y_no_fill={A(b.get('y_given_no_fill'))}, y_all={A(b.get('y_all'))}, adverse_selection={A(b.get('adverse_selection_fill_minus_all'))}")
            mr = b.get("maker_roi_filled") or {}
            for k, v in mr.items():
                L.append(f"  - {k}: n_filled={v.get('n_filled')}, mean_L={v.get('mean_L'):.3f}, hit={v.get('hit_rate'):.3f}, ROI={v.get('roi'):+.3f}, CI_game={v.get('ci95_game')}, CI_date={v.get('ci95_date')}")
        L.append(f"- Shadow audit: meta tickers matched={shadow_out['audit'].get('shadow_meta_matched_tickers')}, sim rows={shadow_out.get('sim_rows')}, sim dates={shadow_out.get('sim_dates')}")
        if shadow_out.get("by_bucket"):
            L.append("\n| Bucket (maker sim) | fill | n_filled | mean_L | hit | ROI | CI(game) | CI(date) |")
            L.append("|---|---|---:|---:|---:|---:|---|---|")
            for b in BUCKETS:
                sb = shadow_out["by_bucket"].get(b["name"], {})
                for tag in ["fill_at_L", "fill_at_L_plus_1c"]:
                    e = sb.get(tag, {})
                    if e.get("n_filled", 0) <= 0:
                        continue
                    cg = e.get("ci95_game"); cd = e.get("ci95_date")
                    L.append(f"| {b['name']} | {tag} | {e.get('n_filled')} | {e.get('mean_L', float('nan')):.3f} | {e.get('hit_rate', float('nan')):.3f} | {A(e.get('roi'))} | {cg} | {cd} |")
    else:
        L.append(f"- Shadow sim unavailable/empty: {shadow_out.get('audit')}")

    L.append("\n## Multiplicity & Gate\n")
    L.append(f"- Total bootstrap tests (hist OOS + F3 taker): {len(tests)}; BH and Holm applied across all tests.")
    hrows = [t for t in tests if t["family"] == "hist_oos" and t.get("bh_q") is not None]
    if hrows:
        bhmin = min(hrows, key=lambda x: x["bh_q"])
        L.append(f"- Min hist BH q: {bhmin['bh_q']:.4f} ({bhmin['fold']}|{bhmin['bucket']}|{bhmin['band']}|{bhmin['cluster']}|{bhmin['metric']})")
    frows = [t for t in tests if t["family"] == "f3_taker" and t.get("bh_q") is not None]
    if frows:
        fb = min(frows, key=lambda x: x["bh_q"])
        L.append(f"- Min F3 taker BH q: {fb['bh_q']:.4f} ({fb['bucket']}|{fb['cluster']}, ROI={fb['estimate']:.4f}, CI=[{fb['ci_lo']:.4f},{fb['ci_hi']:.4f}])")
    L.append(f"- Historical band-gate pass flags: {hist_pass}")
    L.append(f"- Historical all-legs sensitivity pass flags: {hist_all_pass}")
    L.append(f"- F3 pass flags: {f3_pass}")
    L.append(f"- F3 coverage 15-date gate: {f3_coverage_ok} (NHL settled dates={f3_dates}; global panel dates={global_audit['dates']}, tickers={global_audit['unique_tickers']})")
    L.append(f"- **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={bool(deployable)})")

    L.append("\n## Limitations & Hygiene\n")
    for x in res["limitations"]:
        L.append(f"- {x}")
    L.append("- Read-only derived parquet/pkl/json + read-only SQLite `?mode=ro` only on `shadow_quotes.db`; odds_hist.db not opened; no master.db/pm.db/snapshots.db/WAL/SHM touched; no dfo_lines/lineups.db opened; no bets/APIs/secrets/live processes.")
    L.append("- No raw prediction dumps written; only this script, compact JSON and markdown report.")
    open(MD_PATH, "w").write("\n".join(L))
    log(f"wrote {MD_PATH}")

    # ---------------- MASTER_FINDINGS 5-line summary ----------------
    best_hist_f1 = best_hist("F1", "brier_improvement")[:1]
    best_hist_f2 = best_hist("F2", "brier_improvement")[:1]
    best_f3_rows = best_f3()
    bf3 = best_f3_rows[0] if best_f3_rows else None
    sh_l = shadow_out.get("fill_at_L", {}) if shadow_out.get("sim_rows", 0) else {}
    sh_roi = (sh_l.get("maker_roi_filled", {}).get("maker_fee0") or {}) if sh_l else {}
    summary = []
    summary.append(f"\n## FBQ-411 verified summary ({datetime.now(timezone.utc).strftime('%Y-%m-%d')})")
    summary.append(f"1. **Verdict:** **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={bool(deployable)}); CoS-065 Tier-0 NHL goalie/PP-unit/shot-suppression matchup buckets (<=10 pre-registered) tested on causal pre-tip features, F1/F2 real-vig consensus walk-forward (no translated_main_fair), F3 real Kalshi KXNHLPTS asks.")
    summary.append(f"2. **Coverage:** hist contracts={len(contracts)} (Nov28-29 excl={hist_audit['nov_28_29_excluded']}, books<2 excl={hist_audit['books_lt2_excluded']}, translated_main_fair=0); F3 quote_time_log+results: settled NHL tickers={f3_audit['binary_finalized_tickers']} / {f3_dates} ET dates (legs={f3_audit['legs_after_ask_spread']}, band80={f3_audit['legs_band80']}, band90={f3_audit['legs_band90']}, void/scalar excl={f3_audit['void_scalar_excluded']}); global F3 panel {global_audit['unique_tickers']} tickers / {global_audit['dates']} dates; pre-tip confirmed goalie rows={goalie_audit['verified_pretip_goalie_rows']}.")
    n_band_pass = sum(1 for b in BUCKETS if all(hist_pass[b['name']]['F1'][x] for x in ['band80', 'band90'])
                      and all(hist_pass[b['name']]['F2'][x] for x in ['band80', 'band90']))
    n_all_pass = sum(1 for b in BUCKETS if hist_all_pass[b['name']]['F1'] and hist_all_pass[b['name']]['F2'])
    pass_names = [b['name'] for b in BUCKETS if hist_all_pass[b['name']]['F1'] and hist_all_pass[b['name']]['F2']]
    f1_best = (best_hist_f1[0] if best_hist_f1 else None)
    f2_best = (best_hist_f2[0] if best_hist_f2 else None)
    f1_txt = f"{f1_best['bucket']}|{f1_best['band']}|{f1_best['cluster']} est={f1_best['estimate']:.4f} q={f1_best['bh_q']:.4f}" if f1_best else "none"
    f2_txt = f"{f2_best['bucket']}|{f2_best['band']}|{f2_best['cluster']} est={f2_best['estimate']:.4f} q={f2_best['bh_q']:.4f}" if f2_best else "none"
    nh = hist_audit.get('near_certain_band_counts_by_season', {})
    n2425 = nh.get('2024-25', {}); n2526 = nh.get('2025-26', {})
    summary.append(f"3. **F1/F2 OOS vs B1:** band-gate pass buckets={n_band_pass}/10; all-legs sensitivity pass buckets={n_all_pass}/10 {pass_names}; best F1 Brier-improvement={f1_txt}; best F2={f2_txt}; near-certain hist ask bands sparse (2024-25 NO band80={n2425.get('NO_band80')}, band90={n2425.get('NO_band90')}; 2025-26 NO band80={n2526.get('NO_band80')}, band90={n2526.get('NO_band90')}; YES 0).")
    if bf3:
        summary.append(f"4. **F3 real asks & shadow:** best taker ROIs={[(t['bucket'],t['cluster'],round(t['estimate'],4),[round(x,4) if x is not None else None for x in (t['ci_lo'],t['ci_hi'])],round(t['bh_q'],4)) for t in best_f3_rows[:4]]}; shadow sim rows={shadow_out.get('sim_rows')}, fill_L={sh_l.get('fill_rate')}, E[y|fill_L]={sh_l.get('expected_y_given_ask_crosses_bid_pretip')}, maker_fee0_ROI={sh_roi.get('roi') if sh_roi else None}.")
    else:
        summary.append(f"4. **F3 real asks & shadow:** no estimable F3 bucket cells n>={MIN_SEL}; shadow sim rows={shadow_out.get('sim_rows')}.")
    summary.append(f"5. **Artifacts/hygiene:** `{OUT_STEM}.py/.json/.md`; read-only derived parquet/pkl/json + `shadow_quotes.db` `?mode=ro` only, no master.db/pm.db/snapshots.db/WAL/SHM, no dfo_lines/lineups.db, no raw prediction dumps, no bets/APIs/secrets/live processes, no git push.")
    with open(MASTER_PATH, "a") as f:
        f.write("\n".join(summary) + "\n")
    log("appended 5-line summary to MASTER_FINDINGS.md")
    log(f"DONE verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={bool(deployable)}")


if __name__ == "__main__":
    main()
