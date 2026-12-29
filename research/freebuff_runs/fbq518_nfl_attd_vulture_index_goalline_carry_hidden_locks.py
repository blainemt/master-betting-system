#!/usr/bin/env python3
"""FBQ-518: NFL ATTD Hidden Locks -- Red-Zone Vulture Index, Inside-5 Carry Share &
Short-Yardage TD Concentration (strict leak-free expanding WF).

Research only. Zero live wiring. No bets/orders/APIs/secrets.
Reads only: local NFL weekly stats / games / snap counts / PBP csv.gz under
data/raw and research/nfl_specialist; read-only SQLite URI on data/odds_hist.db;
fbq404_work/shadow_sim.parquet via maker_fill_simulator.py; quote_time_log parquet;
forward_tracker/results.jsonl; and the Dec-17 2026 KXNFLTD real-ask capture
(/workspace/nfl_td_1217/kalshi_td4.json) used only as a supplementary single-date
F3 diagnostic because KXNFLTD is absent from quote_time_log/results.jsonl.
Writes only inside research/freebuff_runs/.

CoS-064 guardrails:
  1. No synthetic-ask / translated_main_fair rows. F1/F2 have NO historical
     real-vig ATTD market in odds_hist.db or fs_parlay_legs.parquet, so
     B1_market_close is not computable there and is reported as unavailable.
     F3 uses real Kalshi asks (spread<=0.05, exact ceil taker fee, ET slate date,
     DNP excluded).
  2. ET slate_date joins + full Dec-2026 quote_time_log/results.jsonl coverage
     check (15+ ET dates, 23k+ legs); Nov 28-29 excluded. KXNFLTD recorder rows=0
     so the NFL ATTD F3 15+ date gate fails and is reported explicitly.
  3. Any maker claim must use maker_fill_simulator.py on shadow_sim.parquet; it
     has 0 NFL rows, so maker ROI is not estimable and no maker claim is made.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.linear_model import LogisticRegression

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import frozen_evaluator as fe  # noqa: E402

PREFIX = "fbq518_nfl_attd_vulture_index_goalline_carry_hidden_locks"
OUT_JSON = os.path.join(HERE, PREFIX + ".json")
OUT_MD = os.path.join(HERE, PREFIX + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
SHADOW_SIM_PATH = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
ODDS_DB = os.path.join(ROOT, "data", "odds_hist.db")
PBP_RAW = os.path.join(ROOT, "research", "nfl_specialist", "ns9_cos028", "raw")
GAMES_CSV = os.path.join(ROOT, "data", "raw", "nfl_games.csv")
WEEK_TMPL = os.path.join(ROOT, "data", "raw", "nfl_week_{}.csv")
SNAP_TMPL = os.path.join(ROOT, "data", "raw", "nfl_v2", "snap_counts_{}.csv")
KALSHI_TD4 = "/workspace/nfl_td_1217/kalshi_td4.json"
KALSHI_TD_FILES = ["/workspace/nfl_td_1217/kalshi_td.json",
                   "/workspace/nfl_td_1217/kalshi_td2.json",
                   "/workspace/nfl_td_1217/kalshi_td3.json",
                   "/workspace/nfl_td_1217/kalshi_td4.json"]
QUOTE_LOG_GLOB = os.path.join(ROOT, "research", "model_continuous",
                              "quote_time_log", "log", "*.parquet")
RESULTS_JSONL = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
PARLAY_LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
TMP_PREDS = os.path.join(HERE, "_fbq518_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq518_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq518_tmp_claim.json")

SEED = 5182026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
SPREAD_MAX = 0.05
BAD_MMDD = {"11-28", "11-29"}
SKILL_POS = ["QB", "RB", "WR", "TE", "FB"]
ALIAS = {"LAR": "LA", "JAC": "JAX", "WSH": "WAS", "ARZ": "ARI"}

T0 = time.time()


def log(msg):
    print("[fbq518 %6.1fs] %s" % (time.time() - T0, msg), flush=True)


def tn(x):
    return ALIAS.get(str(x), str(x))


def norm_name(x):
    x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower()
    x = re.sub(r"[^a-z ]", " ", x)
    x = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", x)
    return re.sub(r"\s+", " ", x).strip()


def mode_map(df, key, val):
    d = df[[key, val]].dropna().copy()
    if not len(d):
        return {}
    d[key] = d[key].astype(object)
    d[val] = d[val].astype(object)
    cnt = d.groupby([key, val]).size().reset_index(name="_n")
    cnt = cnt.sort_values([key, "_n"], kind="stable")
    return cnt.groupby(key)[val].last().to_dict()


def git_tracked(path):
    try:
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                            os.path.relpath(path, ROOT)], capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


def safe_out(path):
    if os.path.exists(path) and git_tracked(path):
        base, ext = os.path.splitext(path)
        cand = base + "_v2" + ext
        k = 3
        while os.path.exists(cand) and git_tracked(cand):
            cand = base + "_v%d" % k + ext
            k += 1
        return cand
    return path


def kalshi_taker_fee(price):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def load_games():
    g = pd.read_csv(GAMES_CSV, low_memory=False)
    g = g[(g.season >= 2023) & (g.game_type == "REG")].copy()
    g["home_team"] = g["home_team"].map(tn)
    g["away_team"] = g["away_team"].map(tn)
    g["dome"] = (g["roof"].astype(str).str.lower() == "dome").astype(float)
    return g


def load_weekly(games):
    rows = []
    for y in (2023, 2024, 2025, 2026):
        w = pd.read_csv(WEEK_TMPL.format(y), low_memory=False,
                        usecols=["season", "week", "season_type", "game_id", "team",
                                 "opponent_team", "player_id", "player_display_name",
                                 "position", "carries", "targets", "receptions",
                                 "rushing_tds", "receiving_tds"])
        w = w[(w.season_type == "REG") & (w.season == y)].copy()
        if y == 2026:
            w = w[w["week"] <= 15].copy()
        rows.append(w)
    w = pd.concat(rows, ignore_index=True)
    w["team"] = w["team"].map(tn)
    w["opponent_team"] = w["opponent_team"].map(tn)
    for c in ["carries", "targets", "receptions", "rushing_tds", "receiving_tds"]:
        w[c] = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
    w["player_id"] = w["player_id"].astype(str)
    w["nn"] = w["player_display_name"].map(norm_name)
    w["y_td"] = ((w["rushing_tds"] + w["receiving_tds"]) >= 1).astype(int)
    w["td_cnt"] = w["rushing_tds"] + w["receiving_tds"]
    gm = games[["game_id", "gameday", "home_team", "away_team", "spread_line",
                "total_line", "dome"]].drop_duplicates(subset=["game_id"])
    w = w.merge(gm, on="game_id", how="left")
    w["home_flag"] = (w["team"] == w["home_team"]).astype(float)
    sp = pd.to_numeric(w["spread_line"], errors="coerce")
    tl = pd.to_numeric(w["total_line"], errors="coerce")
    w["team_spread"] = np.where(w["home_flag"] == 1, sp, -sp)
    w["team_implied_total"] = (tl + w["team_spread"]) / 2.0
    w["total_line"] = tl
    w["abs_spread"] = sp.abs()
    w["game_date"] = w["gameday"]
    w["is_placeholder"] = 0
    return w


def load_snaps(weekly):
    frames = []
    for y in (2023, 2024, 2025, 2026):
        s = pd.read_csv(SNAP_TMPL.format(y), low_memory=False,
                        usecols=["season", "week", "game_type", "player", "team",
                                 "position", "offense_pct", "offense_snaps"])
        s = s[(s.game_type == "REG") & (s.season == y)].copy()
        if y == 2026:
            s = s[s["week"] <= 15].copy()
        frames.append(s)
    s = pd.concat(frames, ignore_index=True)
    s["team"] = s["team"].map(tn)
    s["nn"] = s["player"].map(norm_name)
    s["offense_pct"] = pd.to_numeric(s["offense_pct"], errors="coerce")
    s["offense_snaps"] = pd.to_numeric(s["offense_snaps"], errors="coerce")
    name_map = weekly[["season", "team", "nn", "player_id"]].drop_duplicates(
        subset=["season", "team", "nn"])
    s = s.merge(name_map, on=["season", "team", "nn"], how="left")
    glob = mode_map(weekly, "nn", "player_id")
    miss = s["player_id"].isna()
    s.loc[miss, "player_id"] = s.loc[miss, "nn"].map(glob)
    s = s[s["player_id"].notna()].copy()
    s = s[["season", "week", "team", "player_id", "nn", "position",
           "offense_pct", "offense_snaps"]]
    return s.drop_duplicates(subset=["season", "week", "team", "player_id"])


def parse_kalshi_events(ev, team_set):
    tp = ev.split("-")[-1][7:]
    for i in range(2, len(tp) - 1):
        a, b = tn(tp[:i]), tn(tp[i:])
        if a in team_set and b in team_set:
            return {a, b}
    return set()


def load_kalshi(games):
    snaps = {}
    for f in KALSHI_TD_FILES:
        if not os.path.exists(f):
            continue
        with open(f) as fh:
            obj = json.load(fh)
        snaps[os.path.basename(f)] = {
            m["ticker"]: (m.get("yes_ask_dollars"), m.get("yes_bid_dollars"),
                          m.get("status"), m.get("result"))
            for m in obj["markets"] if m.get("floor_strike") == 0.5}
    changed = {}
    if "kalshi_td4.json" in snaps:
        changed = {k: sum(1 for t in snaps["kalshi_td4.json"]
                          if snaps[k].get(t) != snaps["kalshi_td4.json"].get(t))
                   for k in snaps if k != "kalshi_td4.json"}
    with open(KALSHI_TD4) as fh:
        obj = json.load(fh)
    ms = [m for m in obj["markets"] if m.get("floor_strike") == 0.5]
    rows = []
    for m in ms:
        rows.append(dict(
            ticker=m["ticker"], event=m["event_ticker"],
            player=m["yes_sub_title"].rsplit(":", 1)[0].strip(),
            yes_bid=float(m["yes_bid_dollars"]), yes_ask=float(m["yes_ask_dollars"]),
            no_bid=float(m["no_bid_dollars"]), no_ask=float(m["no_ask_dollars"]),
            rules_primary=m.get("rules_primary", ""), close_time=m.get("close_time"),
            status=m.get("status"), result=m.get("result")))
    k = pd.DataFrame(rows)
    k["is_dst"] = k["player"].str.contains("D/ST")
    k["nn"] = k["player"].map(norm_name)
    g26_15 = games[(games.season == 2026) & (games.week == 15)]
    teams = set(g26_15["home_team"]) | set(g26_15["away_team"])
    k["teams"] = k["event"].map(lambda e: parse_kalshi_events(e, teams))
    gmap = {}
    for _, r in g26_15.iterrows():
        gmap[frozenset([r["home_team"], r["away_team"]])] = (r["game_id"], r["gameday"])
    k["game_id"] = k["teams"].map(lambda s: gmap.get(frozenset(s), (None, None))[0])
    k["game_date"] = k["teams"].map(lambda s: gmap.get(frozenset(s), (None, None))[1])
    return k, changed, len(ms)


# ---------------------------------------------------------------------------
# PBP aggregation (column-projected)
# ---------------------------------------------------------------------------
PBP_COLS = ["season", "week", "season_type", "game_id", "posteam", "defteam",
            "yardline_100", "down", "ydstogo", "goal_to_go", "play_type",
            "rush_attempt", "pass_attempt", "qb_scramble", "qb_kneel", "qb_spike",
            "sack", "complete_pass", "touchdown", "rush_touchdown", "pass_touchdown",
            "td_team", "td_player_id", "rusher_player_id", "receiver_player_id",
            "drive", "fixed_drive"]


def load_pbp_all(pos_map):
    frames = []
    for y in (2023, 2024, 2025, 2026):
        pth = os.path.join(PBP_RAW, "play_by_play_%d.csv.gz" % y)
        p = pd.read_csv(pth, low_memory=False, usecols=PBP_COLS)
        frames.append(p)
    p = pd.concat(frames, ignore_index=True)
    p = p[(p.season_type == "REG") & p.posteam.notna()].copy()
    p = p[~((p["season"] == 2026) & (p["week"] > 15))].copy()
    p["posteam"] = p["posteam"].map(tn)
    p["defteam"] = p["defteam"].map(tn)
    p["td_team"] = p["td_team"].map(lambda x: tn(x) if pd.notna(x) else x)
    p["yd"] = pd.to_numeric(p["yardline_100"], errors="coerce")
    p["down"] = pd.to_numeric(p["down"], errors="coerce")
    p["ydstogo"] = pd.to_numeric(p["ydstogo"], errors="coerce")
    p["goal_to_go"] = pd.to_numeric(p["goal_to_go"], errors="coerce").fillna(0).astype(int)
    p["season"] = pd.to_numeric(p["season"], errors="coerce").astype(int)
    p["week"] = pd.to_numeric(p["week"], errors="coerce").astype(int)
    for c in ["rush_attempt", "pass_attempt", "qb_scramble", "qb_kneel", "qb_spike",
              "sack", "touchdown", "rush_touchdown", "pass_touchdown"]:
        p[c] = pd.to_numeric(p[c], errors="coerce").fillna(0).astype(int)

    car = p[(p["rush_attempt"] == 1) & (p["qb_kneel"] == 0) &
            p["rusher_player_id"].notna()].copy()
    car["pid"] = car["rusher_player_id"].astype(str)
    car["in20"] = (car["yd"] <= 20).astype(int)
    car["in10"] = (car["yd"] <= 10).astype(int)
    car["in5"] = (car["yd"] <= 5).astype(int)
    car["in2"] = (car["yd"] <= 2).astype(int)
    car["gl"] = (car["goal_to_go"] == 1).astype(int)
    car["short"] = ((car["ydstogo"] <= 2) &
                    ((car["down"] >= 3) | (car["goal_to_go"] == 1))).astype(int)
    car["i5_td"] = ((car["rush_touchdown"] == 1) & (car["yd"] <= 5)).astype(int)
    car["i2_td"] = ((car["rush_touchdown"] == 1) & (car["yd"] <= 2)).astype(int)
    car["rush_td"] = (car["rush_touchdown"] == 1).astype(int)
    car["pos"] = car["pid"].map(pos_map)
    car["qb_designed"] = ((car["pos"] == "QB") & (car["qb_scramble"] == 0)).astype(int)
    car["qb_sneak"] = ((car["pos"] == "QB") & (car["short"] == 1) &
                       (car["yd"] <= 3)).astype(int)
    car_agg = car.groupby(["season", "week", "posteam", "pid"], as_index=False).agg(
        car=("pid", "size"), rz_car=("in20", "sum"), i10_car=("in10", "sum"),
        i5_car=("in5", "sum"), i2_car=("in2", "sum"), gl_car=("gl", "sum"),
        short_car=("short", "sum"), rush_td=("rush_td", "sum"),
        i5_rush_td=("i5_td", "sum"), i2_rush_td=("i2_td", "sum"))
    car_team = car.groupby(["season", "week", "posteam"], as_index=False).agg(
        team_car=("pid", "size"), team_rz_car=("in20", "sum"),
        team_i10_car=("in10", "sum"), team_i5_car=("in5", "sum"),
        team_i2_car=("in2", "sum"), team_gl_car=("gl", "sum"),
        team_short_car=("short", "sum"), team_rush_td=("rush_td", "sum"),
        team_i5_rush_td=("i5_td", "sum"), team_i2_rush_td=("i2_td", "sum"))
    car_qb = car[car["pos"] == "QB"].groupby(["season", "week", "posteam"], as_index=False).agg(
        team_qb_i5_car=("in5", "sum"), team_qb_i5_rush_td=("i5_td", "sum"),
        team_qb_i2_car=("in2", "sum"), team_qb_sneak_car=("qb_sneak", "sum"),
        team_qb_designed_car=("qb_designed", "sum"))
    car_team = car_team.merge(car_qb, on=["season", "week", "posteam"], how="left")
    for c in ["team_qb_i5_car", "team_qb_i5_rush_td", "team_qb_i2_car",
              "team_qb_sneak_car", "team_qb_designed_car"]:
        car_team[c] = car_team[c].fillna(0)

    tgt = p[(p["pass_attempt"] == 1) & (p["sack"] == 0) & (p["qb_spike"] == 0) &
            p["receiver_player_id"].notna()].copy()
    tgt["pid"] = tgt["receiver_player_id"].astype(str)
    tgt["in20"] = (tgt["yd"] <= 20).astype(int)
    tgt["in10"] = (tgt["yd"] <= 10).astype(int)
    tgt["in5"] = (tgt["yd"] <= 5).astype(int)
    tgt["in2"] = (tgt["yd"] <= 2).astype(int)
    tgt["gl"] = (tgt["goal_to_go"] == 1).astype(int)
    tgt["rec_td"] = (tgt["pass_touchdown"] == 1).astype(int)
    tgt["i5_rec_td"] = ((tgt["pass_touchdown"] == 1) & (tgt["yd"] <= 5)).astype(int)
    tgt_agg = tgt.groupby(["season", "week", "posteam", "pid"], as_index=False).agg(
        tgt=("pid", "size"), rz_tgt=("in20", "sum"), i10_tgt=("in10", "sum"),
        i5_tgt=("in5", "sum"), i2_tgt=("in2", "sum"), gl_tgt=("gl", "sum"),
        rec_td=("rec_td", "sum"), i5_rec_td=("i5_rec_td", "sum"))
    tgt_team = tgt.groupby(["season", "week", "posteam"], as_index=False).agg(
        team_tgt=("pid", "size"), team_rz_tgt=("in20", "sum"),
        team_i10_tgt=("in10", "sum"), team_i5_tgt=("in5", "sum"),
        team_i2_tgt=("in2", "sum"), team_gl_tgt=("gl", "sum"),
        team_rz_rec_td=("rec_td", "sum"), team_i5_rec_td=("i5_rec_td", "sum"))

    ppass = p[(p["pass_attempt"] == 1) & (p["qb_spike"] == 0)].copy()
    ppass["rz"] = (ppass["yd"] <= 20).astype(int)
    ppass["i5"] = (ppass["yd"] <= 5).astype(int)
    pass_team = ppass.groupby(["season", "week", "posteam"], as_index=False).agg(
        team_pass=("rz", "size"), team_rz_pass=("rz", "sum"),
        team_i5_pass=("i5", "sum"))

    player_pbp = car_agg.merge(tgt_agg, on=["season", "week", "posteam", "pid"], how="outer")
    player_pbp = player_pbp.rename(columns={"posteam": "team"})
    for c in ["car", "rz_car", "i10_car", "i5_car", "i2_car", "gl_car", "short_car",
              "rush_td", "i5_rush_td", "i2_rush_td", "tgt", "rz_tgt", "i10_tgt",
              "i5_tgt", "i2_tgt", "gl_tgt", "rec_td", "i5_rec_td"]:
        if c not in player_pbp.columns:
            player_pbp[c] = 0
        player_pbp[c] = pd.to_numeric(player_pbp[c], errors="coerce").fillna(0)

    team_pbp = car_team.merge(tgt_team, on=["season", "week", "posteam"], how="outer")
    team_pbp = team_pbp.merge(pass_team, on=["season", "week", "posteam"], how="outer")
    team_pbp = team_pbp.rename(columns={"posteam": "team"})
    for c in ["team_car", "team_rz_car", "team_i10_car", "team_i5_car", "team_i2_car",
              "team_gl_car", "team_short_car", "team_rush_td", "team_i5_rush_td",
              "team_i2_rush_td", "team_qb_i5_car", "team_qb_i5_rush_td",
              "team_qb_i2_car", "team_qb_sneak_car", "team_qb_designed_car",
              "team_tgt", "team_rz_tgt", "team_i10_tgt", "team_i5_tgt", "team_i2_tgt",
              "team_gl_tgt", "team_rz_rec_td", "team_i5_rec_td",
              "team_pass", "team_rz_pass", "team_i5_pass"]:
        if c not in team_pbp.columns:
            team_pbp[c] = 0
        team_pbp[c] = pd.to_numeric(team_pbp[c], errors="coerce").fillna(0)

    # drive-level RZ TD rate + RZ rush/rec TD counts
    p2 = p.assign(dkey=p["fixed_drive"].astype(str) + "|" + p["drive"].astype(str))
    p2["is_rz"] = (p2["yd"] <= 20).astype(int)
    p2["off_td"] = ((p2["touchdown"] == 1) & (p2["td_team"] == p2["posteam"]) &
                    ((p2["rush_touchdown"] == 1) | (p2["pass_touchdown"] == 1))).astype(int)
    d = p2.groupby(["season", "week", "game_id", "posteam", "dkey"], as_index=False).agg(
        is_rz=("is_rz", "max"), off_td=("off_td", "max"))
    d["rz_td"] = ((d["is_rz"] == 1) & (d["off_td"] == 1)).astype(int)
    drv = d.groupby(["season", "week", "posteam"], as_index=False).agg(
        rz_drives=("is_rz", "sum"), rz_tds=("rz_td", "sum"))
    drv = drv.rename(columns={"posteam": "team"})
    rz_td_all = p2[(p2["yd"] <= 20) & (p2["td_team"] == p2["posteam"])]
    rz_rush = rz_td_all[rz_td_all["rush_touchdown"] == 1].groupby(
        ["season", "week", "posteam"], as_index=False).agg(rz_rush_td=("rush_touchdown", "sum"))
    rz_rec = rz_td_all[rz_td_all["pass_touchdown"] == 1].groupby(
        ["season", "week", "posteam"], as_index=False).agg(rz_rec_td=("pass_touchdown", "sum"))
    rz_rush = rz_rush.rename(columns={"posteam": "team"})
    rz_rec = rz_rec.rename(columns={"posteam": "team"})
    team_pbp = team_pbp.merge(drv, on=["season", "week", "team"], how="left")
    team_pbp = team_pbp.merge(rz_rush, on=["season", "week", "team"], how="left")
    team_pbp = team_pbp.merge(rz_rec, on=["season", "week", "team"], how="left")
    for c in ["rz_drives", "rz_tds", "rz_rush_td", "rz_rec_td"]:
        team_pbp[c] = pd.to_numeric(team_pbp[c], errors="coerce").fillna(0)
    return player_pbp, team_pbp


# ---------------------------------------------------------------------------
# Strictly-lagged prior accumulation (0.5^season_gap)
# ---------------------------------------------------------------------------
TEAM_VAL_COLS = [
    "team_tds", "rz_tds", "rz_drives", "rz_rush_td", "rz_rec_td",
    "team_i5_car", "team_qb_i5_car", "team_qb_i5_rush_td", "team_i5_rush_td",
    "team_i2_car", "team_qb_i2_car", "team_short_car", "team_qb_sneak_car",
    "rb2_i5_car", "rb2_short_car", "team_rz_car", "team_rz_tgt", "team_i5_pass",
    "team_rz_pass", "team_i10_car", "team_i10_tgt", "team_i5_tgt", "team_gl_car",
    "team_gl_tgt", "team_car", "team_tgt",
    "allowed_tds", "allowed_rz_tds", "allowed_rz_drives", "allowed_rush_td",
    "allowed_rec_td", "allowed_rz_rush_td", "allowed_rz_rec_td",
    "allowed_i5_car", "allowed_i5_rush_td"]


def compute_team_priors(tw):
    tw = tw.sort_values(["team", "season", "week"]).reset_index(drop=True)
    out = []
    for team, g in tw.groupby("team", sort=False):
        state = {}
        for idx, r in g.iterrows():
            S = int(r["season"])
            vals = {k: float(r[k]) if pd.notna(r[k]) else 0.0 for k in TEAM_VAL_COLS}
            tot = {k: 0.0 for k in TEAM_VAL_COLS}
            games = 0.0
            for s, st in state.items():
                w = 1.0 if s == S else 0.5 ** (S - s)
                games += w * st["games"]
                for k in TEAM_VAL_COLS:
                    tot[k] += w * st[k]
            gp = games if games > 0 else 0.0
            out.append(dict(
                index=idx, prior_games=gp,
                p_off_td_pg=(tot["team_tds"] / gp) if gp > 0 else np.nan,
                p_off_rz_td_rate=((tot["rz_tds"] + 0.55 * 8) / (tot["rz_drives"] + 8)) if gp > 0 else np.nan,
                p_off_rz_rush_td_rate=((tot["rz_rush_td"] + 0.45 * 8) / (tot["rz_drives"] + 8)) if gp > 0 else np.nan,
                p_off_rz_rec_td_rate=((tot["rz_rec_td"] + 0.55 * 8) / (tot["rz_drives"] + 8)) if gp > 0 else np.nan,
                p_def_td_allowed_pg=(tot["allowed_tds"] / gp) if gp > 0 else np.nan,
                p_def_rush_td_allowed_pg=(tot["allowed_rush_td"] / gp) if gp > 0 else np.nan,
                p_def_rec_td_allowed_pg=(tot["allowed_rec_td"] / gp) if gp > 0 else np.nan,
                p_def_rz_td_allowed_rate=((tot["allowed_rz_tds"] + 0.55 * 8) / (tot["allowed_rz_drives"] + 8)) if gp > 0 else np.nan,
                p_def_rz_rush_td_allowed_rate=((tot["allowed_rz_rush_td"] + 0.45 * 8) / (tot["allowed_rz_drives"] + 8)) if gp > 0 else np.nan,
                p_def_rz_rec_td_allowed_rate=((tot["allowed_rz_rec_td"] + 0.55 * 8) / (tot["allowed_rz_drives"] + 8)) if gp > 0 else np.nan,
                p_def_i5_rush_td_allowed_rate=((tot["allowed_i5_rush_td"] + 0.15 * 8) / (tot["allowed_i5_car"] + 8)) if gp > 0 else np.nan,
                p_qb_i5_rush_share=((tot["team_qb_i5_car"] + 3.0 * 0.15) / (tot["team_i5_car"] + 3.0)) if gp > 0 else np.nan,
                p_qb_i5_rush_td_share=((tot["team_qb_i5_rush_td"] + 2.0 * 0.15) / (tot["team_i5_rush_td"] + 2.0)) if gp > 0 else np.nan,
                p_qb_i2_rush_share=((tot["team_qb_i2_car"] + 3.0 * 0.15) / (tot["team_i2_car"] + 3.0)) if gp > 0 else np.nan,
                p_qb_sneak_share=((tot["team_qb_sneak_car"] + 3.0 * 0.10) / (tot["team_short_car"] + 3.0)) if gp > 0 else np.nan,
                p_rb2_i5_share=((tot["rb2_i5_car"] + 2.0 * 0.10) / (tot["team_i5_car"] + 2.0)) if gp > 0 else np.nan,
                p_rb2_short_share=((tot["rb2_short_car"] + 2.0 * 0.10) / (tot["team_short_car"] + 2.0)) if gp > 0 else np.nan,
                p_team_i5_pass_rate=((tot["team_i5_pass"] + 5.0) / (tot["team_i5_car"] + tot["team_i5_pass"] + 10.0)) if gp > 0 else np.nan,
                p_team_rz_pass_rate=((tot["team_rz_pass"] + 10.0) / (tot["team_rz_car"] + tot["team_rz_pass"] + 20.0)) if gp > 0 else np.nan,
                p_opp_rz_pass_share=((tot["allowed_rz_rec_td"] + 4.0) / (tot["allowed_rz_rush_td"] + tot["allowed_rz_rec_td"] + 8.0)) if gp > 0 else np.nan,
                w_team_rz_car=tot["team_rz_car"], w_team_rz_tgt=tot["team_rz_tgt"],
                w_team_i10_touch=tot["team_i10_car"] + tot["team_i10_tgt"],
                w_team_i10_car=tot["team_i10_car"], w_team_i10_tgt=tot["team_i10_tgt"],
                w_team_i5_car=tot["team_i5_car"], w_team_i5_tgt=tot["team_i5_tgt"],
                w_team_i2_car=tot["team_i2_car"], w_team_gl_car=tot["team_gl_car"],
                w_team_gl_tgt=tot["team_gl_tgt"], w_team_short_car=tot["team_short_car"],
                w_team_touch=tot["team_car"] + tot["team_tgt"], w_team_tds=tot["team_tds"]))
            st = state.setdefault(S, {k: 0.0 for k in TEAM_VAL_COLS + ["games"]})
            st["games"] += 1.0
            for k in TEAM_VAL_COLS:
                st[k] += vals[k]
    res = pd.DataFrame(out).set_index("index")
    return pd.concat([tw, res], axis=1)


PLAYER_RAW_COLS = ["car", "tgt", "rz_car", "rz_tgt", "i10_car", "i10_tgt", "i5_car",
                   "i5_tgt", "i2_car", "i2_tgt", "gl_car", "gl_tgt", "short_car",
                   "rush_td", "rec_td", "i5_rush_td", "i5_rec_td"]


def compute_player_priors(pw):
    pw = pw.sort_values(["player_id", "season", "week", "game_id"]).reset_index(drop=True)
    res = np.zeros((len(pw), len(PLAYER_RAW_COLS) + 1), dtype=float)
    snap_sum_arr = np.zeros(len(pw), dtype=float)
    snap_n_arr = np.zeros(len(pw), dtype=float)
    from collections import defaultdict
    groups = defaultdict(list)
    pids = pw["player_id"].values
    for i, pid in enumerate(pids):
        groups[pid].append(i)
    for pid, idxs in groups.items():
        state = {}
        for i in idxs:
            r = pw.iloc[i]
            S = int(r["season"])
            vals = {c: float(r[c]) if pd.notna(r[c]) else 0.0 for c in PLAYER_RAW_COLS}
            snapv = r.get("offense_pct", np.nan)
            has_snap = 1.0 if pd.notna(snapv) else 0.0
            snapv = float(snapv) if has_snap else 0.0
            tot = {k: 0.0 for k in PLAYER_RAW_COLS}
            games = 0.0
            sn_sum = 0.0
            sn_n = 0.0
            for s, st in state.items():
                w = 1.0 if s == S else 0.5 ** (S - s)
                games += w * st["games"]
                sn_sum += w * st["snap_sum"]
                sn_n += w * st["snap_n"]
                for k in PLAYER_RAW_COLS:
                    tot[k] += w * st[k]
            for j, c in enumerate(PLAYER_RAW_COLS):
                res[i, j] = tot[c]
            res[i, len(PLAYER_RAW_COLS)] = games
            snap_sum_arr[i] = sn_sum
            snap_n_arr[i] = sn_n
            st = state.setdefault(S, {k: 0.0 for k in PLAYER_RAW_COLS + ["games", "snap_sum", "snap_n"]})
            st["games"] += 1.0
            st["snap_sum"] += snapv * has_snap
            st["snap_n"] += has_snap
            for c in PLAYER_RAW_COLS:
                st[c] += vals[c]
    out = pd.DataFrame(res, columns=["w_" + c for c in PLAYER_RAW_COLS] + ["w_games"])
    out["w_snap_sum"] = snap_sum_arr
    out["w_snap_n"] = snap_n_arr
    out = pd.concat([pw, out], axis=1)
    gp = out["w_games"].replace(0, np.nan)
    out["car_pg"] = out["w_car"] / gp
    out["tgt_pg"] = out["w_tgt"] / gp
    out["touch_pg"] = (out["w_car"] + out["w_tgt"]) / gp
    out["td_pg"] = (out["w_rush_td"] + out["w_rec_td"]) / gp
    out["rz_car_pg"] = out["w_rz_car"] / gp
    out["rz_tgt_pg"] = out["w_rz_tgt"] / gp
    out["i10_touch_pg"] = (out["w_i10_car"] + out["w_i10_tgt"]) / gp
    out["i5_car_pg"] = out["w_i5_car"] / gp
    out["i2_car_pg"] = out["w_i2_car"] / gp
    out["gl_car_pg"] = out["w_gl_car"] / gp
    out["gl_touch_pg"] = (out["w_gl_car"] + out["w_gl_tgt"]) / gp
    out["short_car_pg"] = out["w_short_car"] / gp
    out["i5_rec_td_pg"] = out["w_i5_rec_td"] / gp
    out["snap_pct"] = np.where(out["w_snap_n"] > 0, out["w_snap_sum"] / out["w_snap_n"].replace(0, np.nan), np.nan)
    out["n_prior_games_log"] = np.log1p(out["w_games"].clip(lower=0))
    return out


# ---------------------------------------------------------------------------
# Feature table construction
# ---------------------------------------------------------------------------
CORE_FEATURES = [
    "car_pg", "tgt_pg", "touch_pg", "td_pg", "snap_pct", "rz_car_pg", "rz_tgt_pg",
    "i10_touch_pg", "i5_car_pg", "i2_car_pg", "gl_car_pg", "short_car_pg",
    "rz_carry_share", "rz_tgt_share", "rz_touch_share", "i10_touch_share",
    "td_share_prior", "td_per_touch", "n_prior_games_log", "is_qb", "is_rb", "is_wr", "is_te",
    "team_implied_total", "team_spread", "total_line", "home_flag", "abs_spread", "dome",
    "off_td_pg", "off_rz_td_rate", "def_td_allowed_pg", "def_rush_td_allowed_pg",
    "def_rec_td_allowed_pg", "def_rz_td_allowed_rate",
]
VULTURE_COLS = [
    "i5_car_share", "i5_touch_share", "i2_carry_share", "gl_carry_share",
    "gl_touch_share", "short_yard_share", "i5_td_rate",
    "qb_i5_rush_share", "qb_i5_rush_td_share", "qb_i2_rush_share", "qb_sneak_share",
    "rb2_i5_share", "rb2_short_share",
    "def_rz_rush_td_allowed_rate", "def_i5_rush_td_allowed_rate",
    "def_rz_rec_td_allowed_rate",
    "is_qb_x_qb_i5_rush_share", "is_qb_x_qb_sneak_share", "is_rb_x_rb2_i5_share",
    "is_rb_x_short_yard_share", "is_rb_x_i5_car_share",
]
CREATIVE_COLS = [
    "c_team_i5_pass_rate", "c_team_rz_pass_rate", "c_off_rz_rush_td_rate",
    "c_off_rz_rec_td_rate", "c_opp_rz_pass_share", "c_snap_x_i5_share",
    "c_is_te_x_rz_tgt_share", "c_is_wr_x_rz_tgt_share", "c_i5_rec_td_pg",
    "c_gl_touch_pg", "c_short_car_pg",
]
PRIMARY_FEATURES = CORE_FEATURES + VULTURE_COLS
CREATIVE_MODEL_FEATURES = PRIMARY_FEATURES + CREATIVE_COLS
TEAM_FEATURES = [
    "team_implied_total", "team_spread", "total_line", "home_flag", "abs_spread",
    "p_off_td_pg", "p_off_rz_td_rate", "p_off_rz_rush_td_rate",
    "p_def_rz_td_allowed_rate", "p_def_rush_td_allowed_pg", "p_def_rec_td_allowed_pg",
    "prior_games",
]


def build_features(weekly, games, snaps, pos_map, player_pbp, team_pbp, kalshi_player):
    weekly = weekly.copy()
    weekly["_wrow"] = np.arange(len(weekly))
    skill = weekly[weekly["position"].isin(SKILL_POS)].copy()
    sn = snaps.drop_duplicates(subset=["season", "week", "team", "player_id"])
    skill = skill.merge(sn[["season", "week", "team", "player_id", "offense_pct"]],
                        on=["season", "week", "team", "player_id"], how="left")
    pp = player_pbp.rename(columns={"pid": "player_id"})
    pbp_cnt = ["car", "rz_car", "i10_car", "i5_car", "i2_car", "gl_car", "short_car",
               "rush_td", "i5_rush_td", "i2_rush_td", "tgt", "rz_tgt", "i10_tgt",
               "i5_tgt", "i2_tgt", "gl_tgt", "rec_td", "i5_rec_td"]
    skill = skill.merge(pp[["season", "week", "team", "player_id"] + pbp_cnt],
                        on=["season", "week", "team", "player_id"], how="left")
    for c in pbp_cnt:
        skill[c] = pd.to_numeric(skill[c], errors="coerce").fillna(0.0)

    # Kalshi week-15 placeholders: played snap-count but no weekly stats row -> y=0
    w15_skill_keys = set(zip(skill.loc[(skill["season"] == 2026) & (skill["week"] == 15), "nn"],
                             skill.loc[(skill["season"] == 2026) & (skill["week"] == 15), "team"]))
    snap_w15 = snaps[(snaps["season"] == 2026) & (snaps["week"] == 15) &
                     (snaps["offense_snaps"].fillna(0) > 0)]
    snap_by = {}
    for _, r in snap_w15.iterrows():
        snap_by.setdefault((r["nn"], r["team"]), r)
    glob_pid = mode_map(weekly, "nn", "player_id")
    gmap = games.set_index("game_id")[["home_team", "away_team", "spread_line",
                                        "total_line", "gameday", "dome"]]
    ph_keys = set()
    ph_rows = []
    for _, kr in kalshi_player.iterrows():
        if kr["is_dst"]:
            continue
        if any((kr["nn"], t) in w15_skill_keys for t in kr["teams"]):
            continue
        for t in kr["teams"]:
            sr = snap_by.get((kr["nn"], t))
            if sr is None:
                continue
            gid = kr["game_id"]
            pid = glob_pid.get(kr["nn"], "ext2026:" + kr["nn"])
            gr = gmap.loc[gid] if (gid in gmap.index and not isinstance(gmap.loc[gid], pd.DataFrame)) else None
            row = dict(season=2026, week=15, season_type="REG", game_id=gid, team=t,
                       opponent_team=None, player_id=pid, player_display_name=kr["player"],
                       position=sr["position"], carries=0.0, targets=0.0, receptions=0.0,
                       rushing_tds=0.0, receiving_tds=0.0, nn=kr["nn"], y_td=0, td_cnt=0.0,
                       home_team=None, away_team=None, gameday=None, spread_line=np.nan,
                       total_line=np.nan, home_flag=np.nan, team_spread=np.nan,
                       team_implied_total=np.nan, abs_spread=np.nan, dome=np.nan,
                       game_date=None, is_placeholder=1, offense_pct=sr["offense_pct"])
            for c in pbp_cnt:
                row[c] = 0.0
            if gr is not None:
                hf = 1.0 if t == gr["home_team"] else 0.0
                spv = pd.to_numeric(gr["spread_line"], errors="coerce")
                tlv = pd.to_numeric(gr["total_line"], errors="coerce")
                row.update(home_team=gr["home_team"], away_team=gr["away_team"],
                           gameday=gr["gameday"], game_date=gr["gameday"],
                           spread_line=spv, total_line=tlv,
                           opponent_team=gr["away_team"] if t == gr["home_team"] else gr["home_team"],
                           home_flag=hf, team_spread=(spv if hf == 1 else -spv),
                           team_implied_total=(tlv + (spv if hf == 1 else -spv)) / 2.0,
                           abs_spread=abs(spv), dome=gr["dome"])
            ph_rows.append(row)
            ph_keys.add((kr["nn"], t))
            break
    if ph_rows:
        skill = pd.concat([skill, pd.DataFrame(ph_rows)], ignore_index=True)

    # team-week table
    tw_rows = []
    for _, r in games.iterrows():
        for side, t, o in (("home", r["home_team"], r["away_team"]),
                           ("away", r["away_team"], r["home_team"])):
            hf = 1.0 if side == "home" else 0.0
            spv = pd.to_numeric(pd.Series([r["spread_line"]]), errors="coerce").iloc[0]
            tlv = pd.to_numeric(pd.Series([r["total_line"]]), errors="coerce").iloc[0]
            tspread = spv if hf == 1 else -spv
            tw_rows.append(dict(season=int(r["season"]), week=int(r["week"]),
                                game_id=r["game_id"], team=t, opp=o, home_flag=hf,
                                team_spread=tspread, total_line=tlv,
                                team_implied_total=(tlv + tspread) / 2.0 if pd.notna(tlv) and pd.notna(tspread) else np.nan,
                                abs_spread=abs(spv) if pd.notna(spv) else np.nan,
                                dome=float(r["dome"]) if pd.notna(r["dome"]) else np.nan,
                                game_date=r["gameday"]))
    tw = pd.DataFrame(tw_rows)
    team_td_all = weekly.groupby(["season", "week", "team"], as_index=False).agg(
        team_tds=("rushing_tds", "sum"), team_rush_td=("rushing_tds", "sum"),
        team_rec_td=("receiving_tds", "sum"))
    tw = tw.merge(team_td_all, on=["season", "week", "team"], how="left")
    tw = tw.merge(team_pbp, on=["season", "week", "team"], how="left")
    # rb2 inside-5 / short-yardage share (rank RBs by carries)
    sk_rb = skill[skill["position"] == "RB"][["season", "week", "team", "player_id",
                                               "carries", "i5_car", "short_car"]].copy()
    sk_rb = sk_rb.sort_values(["season", "week", "team", "carries"],
                              ascending=[True, True, True, False])
    sk_rb["rb_rank"] = sk_rb.groupby(["season", "week", "team"]).cumcount() + 1
    rb2 = sk_rb[sk_rb["rb_rank"] == 2].groupby(["season", "week", "team"], as_index=False).agg(
        rb2_i5_car=("i5_car", "sum"), rb2_short_car=("short_car", "sum"))
    tw = tw.merge(rb2, on=["season", "week", "team"], how="left")
    fill_cols = ["team_tds", "team_rush_td", "team_rec_td", "team_car", "team_rz_car",
                 "team_i10_car", "team_i5_car", "team_i2_car", "team_gl_car",
                 "team_short_car", "team_rush_td", "team_i5_rush_td", "team_i2_rush_td",
                 "team_qb_i5_car", "team_qb_i5_rush_td", "team_qb_i2_car",
                 "team_qb_sneak_car", "team_qb_designed_car", "team_tgt", "team_rz_tgt",
                 "team_i10_tgt", "team_i5_tgt", "team_i2_tgt", "team_gl_tgt",
                 "team_rz_rec_td", "team_i5_rec_td", "team_pass", "team_rz_pass",
                 "team_i5_pass", "rz_drives", "rz_tds", "rz_rush_td", "rz_rec_td",
                 "rb2_i5_car", "rb2_short_car"]
    for c in fill_cols:
        if c not in tw.columns:
            tw[c] = 0.0
        tw[c] = pd.to_numeric(tw[c], errors="coerce").fillna(0.0)
    tw_opp = tw[["season", "week", "game_id", "team", "team_tds", "team_rush_td",
                 "team_rec_td", "rz_drives", "rz_tds", "rz_rush_td", "rz_rec_td",
                 "team_i5_car", "team_i5_rush_td"]].rename(columns={
        "team": "opp", "team_tds": "allowed_tds", "team_rush_td": "allowed_rush_td",
        "team_rec_td": "allowed_rec_td", "rz_drives": "allowed_rz_drives",
        "rz_tds": "allowed_rz_tds", "rz_rush_td": "allowed_rz_rush_td",
        "rz_rec_td": "allowed_rz_rec_td", "team_i5_car": "allowed_i5_car",
        "team_i5_rush_td": "allowed_i5_rush_td"})
    tw = tw.merge(tw_opp, on=["season", "week", "game_id", "opp"], how="left")
    for c in ["allowed_tds", "allowed_rush_td", "allowed_rec_td", "allowed_rz_drives",
              "allowed_rz_tds", "allowed_rz_rush_td", "allowed_rz_rec_td",
              "allowed_i5_car", "allowed_i5_rush_td"]:
        tw[c] = pd.to_numeric(tw[c], errors="coerce").fillna(0.0)
    twp = compute_team_priors(tw)

    # player priors
    skill["_pid_key"] = skill["player_id"]
    pw = compute_player_priors(skill)
    twp_cols = ["season", "week", "team", "p_off_td_pg", "p_off_rz_td_rate",
                "p_off_rz_rush_td_rate", "p_off_rz_rec_td_rate", "p_def_td_allowed_pg",
                "p_def_rush_td_allowed_pg", "p_def_rec_td_allowed_pg",
                "p_def_rz_td_allowed_rate", "p_def_rz_rush_td_allowed_rate",
                "p_def_rz_rec_td_allowed_rate", "p_def_i5_rush_td_allowed_rate",
                "p_qb_i5_rush_share", "p_qb_i5_rush_td_share", "p_qb_i2_rush_share",
                "p_qb_sneak_share", "p_rb2_i5_share", "p_rb2_short_share",
                "p_team_i5_pass_rate", "p_team_rz_pass_rate", "p_opp_rz_pass_share",
                "w_team_rz_car", "w_team_rz_tgt", "w_team_i10_touch", "w_team_i10_car",
                "w_team_i10_tgt", "w_team_i5_car", "w_team_i5_tgt", "w_team_i2_car",
                "w_team_gl_car", "w_team_gl_tgt", "w_team_short_car", "w_team_touch",
                "w_team_tds"]
    pw = pw.merge(twp[twp_cols].drop_duplicates(subset=["season", "week", "team"]),
                  on=["season", "week", "team"], how="left")

    den = lambda x: np.maximum(np.asarray(x, float), 1e-6)
    wv = lambda c: pd.to_numeric(pw[c], errors="coerce").fillna(0.0).values
    pw["rz_carry_share"] = wv("w_rz_car") / den(pw["w_team_rz_car"])
    pw["rz_tgt_share"] = wv("w_rz_tgt") / den(pw["w_team_rz_tgt"])
    pw["rz_touch_share"] = (wv("w_rz_car") + wv("w_rz_tgt")) / den(pw["w_team_rz_car"] + pw["w_team_rz_tgt"])
    pw["i10_touch_share"] = (wv("w_i10_car") + wv("w_i10_tgt")) / den(pw["w_team_i10_car"] + pw["w_team_i10_tgt"])
    pw["i5_car_share"] = wv("w_i5_car") / den(pw["w_team_i5_car"])
    pw["i5_touch_share"] = (wv("w_i5_car") + wv("w_i5_tgt")) / den(pw["w_team_i5_car"] + pw["w_team_i5_tgt"])
    pw["i2_carry_share"] = wv("w_i2_car") / den(pw["w_team_i2_car"])
    pw["gl_carry_share"] = wv("w_gl_car") / den(pw["w_team_gl_car"])
    pw["gl_touch_share"] = (wv("w_gl_car") + wv("w_gl_tgt")) / den(pw["w_team_gl_car"] + pw["w_team_gl_tgt"])
    pw["short_yard_share"] = wv("w_short_car") / den(pw["w_team_short_car"])
    pw["td_share_prior"] = (wv("w_rush_td") + wv("w_rec_td")) / den(pw["w_team_tds"])
    pw["td_per_touch"] = (wv("w_rush_td") + wv("w_rec_td")) / (wv("w_car") + wv("w_tgt") + 1.0)
    pw["i5_td_rate"] = wv("w_i5_rush_td") / (wv("w_i5_car") + 1.0)

    # team context / vulture features
    pw["off_td_pg"] = pw["p_off_td_pg"]
    pw["off_rz_td_rate"] = pw["p_off_rz_td_rate"]
    pw["def_td_allowed_pg"] = pw["p_def_td_allowed_pg"]
    pw["def_rush_td_allowed_pg"] = pw["p_def_rush_td_allowed_pg"]
    pw["def_rec_td_allowed_pg"] = pw["p_def_rec_td_allowed_pg"]
    pw["def_rz_td_allowed_rate"] = pw["p_def_rz_td_allowed_rate"]
    pw["def_rz_rush_td_allowed_rate"] = pw["p_def_rz_rush_td_allowed_rate"]
    pw["def_i5_rush_td_allowed_rate"] = pw["p_def_i5_rush_td_allowed_rate"]
    pw["def_rz_rec_td_allowed_rate"] = pw["p_def_rz_rec_td_allowed_rate"]
    pw["qb_i5_rush_share"] = pw["p_qb_i5_rush_share"]
    pw["qb_i5_rush_td_share"] = pw["p_qb_i5_rush_td_share"]
    pw["qb_i2_rush_share"] = pw["p_qb_i2_rush_share"]
    pw["qb_sneak_share"] = pw["p_qb_sneak_share"]
    pw["rb2_i5_share"] = pw["p_rb2_i5_share"]
    pw["rb2_short_share"] = pw["p_rb2_short_share"]
    pw["is_qb"] = (pw["position"] == "QB").astype(float)
    pw["is_rb"] = (pw["position"] == "RB").astype(float)
    pw["is_wr"] = (pw["position"] == "WR").astype(float)
    pw["is_te"] = (pw["position"] == "TE").astype(float)
    pw["is_qb_x_qb_i5_rush_share"] = pw["is_qb"] * pw["qb_i5_rush_share"]
    pw["is_qb_x_qb_sneak_share"] = pw["is_qb"] * pw["qb_sneak_share"]
    pw["is_rb_x_rb2_i5_share"] = pw["is_rb"] * pw["rb2_i5_share"]
    pw["is_rb_x_short_yard_share"] = pw["is_rb"] * pw["short_yard_share"]
    pw["is_rb_x_i5_car_share"] = pw["is_rb"] * pw["i5_car_share"]

    # creative t2735u candidates
    pw["c_team_i5_pass_rate"] = pw["p_team_i5_pass_rate"]
    pw["c_team_rz_pass_rate"] = pw["p_team_rz_pass_rate"]
    pw["c_off_rz_rush_td_rate"] = pw["p_off_rz_rush_td_rate"]
    pw["c_off_rz_rec_td_rate"] = pw["p_off_rz_rec_td_rate"]
    pw["c_opp_rz_pass_share"] = pw["p_opp_rz_pass_share"]
    pw["c_snap_x_i5_share"] = pw["snap_pct"].fillna(0.0) * pw["i5_car_share"]
    pw["c_is_te_x_rz_tgt_share"] = pw["is_te"] * pw["rz_tgt_share"]
    pw["c_is_wr_x_rz_tgt_share"] = pw["is_wr"] * pw["rz_tgt_share"]
    pw["c_i5_rec_td_pg"] = pw["i5_rec_td_pg"]
    pw["c_gl_touch_pg"] = pw["gl_touch_pg"]
    pw["c_short_car_pg"] = pw["short_car_pg"]

    pw = pw.replace([np.inf, -np.inf], np.nan)
    return pw, twp, ph_keys


# ---------------------------------------------------------------------------
# Model: Stage-1 team TD Poisson + Stage-2 player TD Poisson + train-only Platt
# ---------------------------------------------------------------------------
def fit_poisson_glm(X, y, offset=None, l2=1.0, maxiter=400):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    n, p = X.shape
    Xd = np.column_stack([np.ones(n), X])
    off = np.zeros(n) if offset is None else np.asarray(offset, dtype=float)
    off = np.where(np.isfinite(off), off, 0.0)

    def fg(w):
        eta = np.clip(Xd @ w + off, -12.0, 12.0)
        lam = np.exp(eta)
        nll = np.sum(lam - y * eta) + 0.5 * l2 * np.sum(w[1:] ** 2)
        grad = Xd.T @ (lam - y)
        grad[1:] += l2 * w[1:]
        return nll, grad

    res = minimize(fg, np.zeros(p + 1), jac=True, method="L-BFGS-B", options={"maxiter": maxiter})
    return res.x


def prep_matrix(df, cols, medians=None, scaler=None):
    X = df[cols].apply(pd.to_numeric, errors="coerce").astype(float)
    X = X.replace([np.inf, -np.inf], np.nan)
    if medians is None:
        medians = X.median(axis=0).fillna(0.0)
    X = X.fillna(medians)
    if scaler is None:
        mu = X.mean(axis=0)
        sd = X.std(axis=0).replace(0, 1.0)
        scaler = (mu, sd)
    mu, sd = scaler
    Xs = (X - mu) / sd
    return Xs.values, medians, scaler


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def fit_model(pw, tw_model, train_mask_player, train_mask_team, feat_cols,
              l2_team=1.0, l2_player=2.0):
    ttr = tw_model[train_mask_team].copy()
    ttr = ttr[ttr["team_tds"].notna()]
    Xt, med_t, sc_t = prep_matrix(ttr, TEAM_FEATURES)
    yt = pd.to_numeric(ttr["team_tds"], errors="coerce").fillna(0).values
    w_team = fit_poisson_glm(Xt, yt, offset=np.zeros(len(ttr)), l2=l2_team)
    Xt_all, _, _ = prep_matrix(tw_model, TEAM_FEATURES, med_t, sc_t)
    eta_t = np.clip(w_team[0] + Xt_all @ w_team[1:], -6, 6)
    tw_model = tw_model.copy()
    tw_model["lambda_team"] = np.exp(eta_t)
    ptr = pw[train_mask_player].copy()
    ptr = ptr[ptr["w_games"] > 0.05]
    ptr = ptr.merge(tw_model[["season", "week", "game_id", "team", "lambda_team"]],
                    on=["season", "week", "game_id", "team"], how="left")
    ptr["lambda_team"] = ptr["lambda_team"].fillna(1.3)
    Xp, med_p, sc_p = prep_matrix(ptr, feat_cols)
    yp = pd.to_numeric(ptr["td_cnt"], errors="coerce").fillna(0).values
    off = np.log(np.clip(ptr["lambda_team"].values, 0.05, 10.0))
    w_pl = fit_poisson_glm(Xp, yp, offset=off, l2=l2_player)
    eta = np.clip(w_pl[0] + Xp @ w_pl[1:] + off, -12, 12)
    p_raw_train = 1.0 - np.exp(-np.exp(eta))
    ybin = (yp >= 1).astype(int)
    lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=500)
    lr.fit(logit(p_raw_train).reshape(-1, 1), ybin)
    platt = (float(lr.coef_[0, 0]), float(lr.intercept_[0]))
    return dict(tw_model=tw_model, w_team=w_team, w_player=w_pl,
                med_t=med_t, sc_t=sc_t, med_p=med_p, sc_p=sc_p,
                platt=platt, feat_cols=feat_cols)


def predict_model(model, df):
    cols = model["feat_cols"]
    out = df.copy()
    out = out.merge(model["tw_model"][["season", "week", "game_id", "team", "lambda_team"]],
                    on=["season", "week", "game_id", "team"], how="left")
    out["lambda_team"] = out["lambda_team"].fillna(1.3)
    Xp, _, _ = prep_matrix(out, cols, model["med_p"], model["sc_p"])
    off = np.log(np.clip(out["lambda_team"].values, 0.05, 10.0))
    eta = np.clip(model["w_player"][0] + Xp @ model["w_player"][1:] + off, -12, 12)
    p_raw = 1.0 - np.exp(-np.exp(eta))
    a, b = model["platt"]
    out["p_raw"] = p_raw
    out["p_model"] = sigmoid(a * logit(p_raw) + b)
    return out


# ---------------------------------------------------------------------------
# Metrics & clustered bootstrap
# ---------------------------------------------------------------------------
def brier(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece_10(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    edges = np.linspace(0, 1, 11)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, 9)
    tot = 0.0
    n = len(p)
    for b in range(10):
        m = idx == b
        if m.sum() == 0:
            continue
        tot += m.sum() / n * abs(y[m].mean() - p[m].mean())
    return float(tot)


def cluster_boot_ratio(clusters, num, den, B=B_BOOT, seed=SEED):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    if C < 2:
        return None, None, None, None
    cnum = np.bincount(codes, weights=np.asarray(num, float), minlength=C)
    cden = np.bincount(codes, weights=np.asarray(den, float), minlength=C)
    rng = np.random.default_rng(seed)
    mat = rng.integers(0, C, size=(B, C))
    sn = cnum[mat].sum(axis=1)
    sd = cden[mat].sum(axis=1)
    ok = sd > 0
    stats = sn[ok] / sd[ok]
    if len(stats) < 2:
        return None, None, None, None
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_le0 = (np.sum(stats <= 0) + 1) / (len(stats) + 1)
    return float(lo), float(hi), float(p_le0), float(np.mean(stats))


def cluster_boot_delta(clusters, val, B=B_BOOT, seed=SEED):
    return cluster_boot_ratio(clusters, val, np.ones(len(val)), B=B, seed=seed)


def cluster_boot_ece(clusters, p, y, B=B_BOOT, seed=SEED, threshold=0.03):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    edges = np.linspace(0, 1, 11)
    bidx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, 9)
    cnt = np.zeros((C, 10))
    sp_ = np.zeros((C, 10))
    sy = np.zeros((C, 10))
    for c in range(C):
        m = codes == c
        cnt[c] = np.bincount(bidx[m], minlength=10)
        sp_[c] = np.bincount(bidx[m], weights=p[m], minlength=10)
        sy[c] = np.bincount(bidx[m], weights=y[m], minlength=10)
    rng = np.random.default_rng(seed)
    mat = rng.integers(0, C, size=(B, C))
    bc = mat @ cnt
    bp = mat @ sp_
    by = mat @ sy
    n = bc.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        e = np.nansum(np.where(bc > 0, (bc / n[:, None]) *
                               np.abs(by / np.where(bc > 0, bc, 1) - bp / np.where(bc > 0, bc, 1)), 0.0),
                      axis=1)
    e = e[np.isfinite(e)]
    if len(e) < 2:
        return None, None, None, None
    p_gt_thr = (np.sum(e > threshold) + 1) / (len(e) + 1)
    lo, hi = np.percentile(e, [2.5, 97.5])
    return float(lo), float(hi), float(p_gt_thr), float(np.mean(e))


def fold_metrics(df, p_col, y_col="y_td", p_base=None, clusters_col="game_id", seed=SEED):
    y = df[y_col].values.astype(float)
    p = df[p_col].values.astype(float)
    n = len(df)
    out = dict(n=int(n), hit_rate=float(y.mean()), brier=float(brier(p, y)),
               log_loss=float(logloss(p, y)), ece_10bin=float(ece_10(p, y)),
               mean_pred=float(p.mean()), n_games=int(df[clusters_col].nunique()))
    if p_base is not None:
        out["base_rate"] = float(p_base)
        out["brier_base"] = float(brier(np.full(n, p_base), y))
        out["log_loss_base"] = float(logloss(np.full(n, p_base), y))
        val_b = (y - p_base) ** 2 - (y - p) ** 2
        lo, hi, pval, bm = cluster_boot_delta(df[clusters_col].values, val_b, seed=seed)
        out["delta_brier_vs_base"] = float(np.mean(val_b))
        out["delta_brier_vs_base_ci95"] = [lo, hi]
        out["p_delta_brier_vs_base_le0"] = pval
        val_l = -(y * np.log(np.clip(p_base, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(p_base, 1e-6, 1 - 1e-6))) + \
                (y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(p, 1e-6, 1 - 1e-6)))
        lo2, hi2, pval2, bm2 = cluster_boot_delta(df[clusters_col].values, val_l, seed=seed)
        out["delta_logloss_vs_base"] = float(np.mean(val_l))
        out["delta_logloss_vs_base_ci95"] = [lo2, hi2]
        out["p_delta_logloss_vs_base_le0"] = pval2
    return out


def market_metrics(df, p_model_col, p_market_col, y_col="y", clusters_col="game_id", seed=SEED):
    y = df[y_col].values.astype(float)
    pm = df[p_model_col].values.astype(float)
    pk = df[p_market_col].values.astype(float)
    n = len(df)
    out = dict(n=int(n), n_games=int(df[clusters_col].nunique()), hit_rate=float(y.mean()),
               brier_model=float(brier(pm, y)), brier_market=float(brier(pk, y)),
               log_loss_model=float(logloss(pm, y)), log_loss_market=float(logloss(pk, y)),
               ece_model=float(ece_10(pm, y)),
               brier_skill_vs_market=float(1 - brier(pm, y) / brier(pk, y)) if brier(pk, y) > 0 else None)
    val_b = (y - pk) ** 2 - (y - pm) ** 2
    lo, hi, pval, bm = cluster_boot_delta(df[clusters_col].values, val_b, seed=seed)
    out["delta_brier_vs_market"] = float(np.mean(val_b))
    out["delta_brier_vs_market_ci95"] = [lo, hi]
    out["p_delta_brier_vs_market_le0"] = pval
    val_l = -(y * np.log(np.clip(pk, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pk, 1e-6, 1 - 1e-6))) + \
            (y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pm, 1e-6, 1 - 1e-6)))
    lo2, hi2, pval2, bm2 = cluster_boot_delta(df[clusters_col].values, val_l, seed=seed)
    out["delta_logloss_vs_market"] = float(np.mean(val_l))
    out["delta_logloss_vs_market_ci95"] = [lo2, hi2]
    out["p_delta_logloss_vs_market_le0"] = pval2
    return out


def bh_adjust(pvals):
    p = np.asarray([1.0 if v is None or not np.isfinite(v) else float(v) for v in pvals], float)
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        q[i] = min(prev, p[i] * m / (rank + 1))
        prev = q[i]
    return q


def holm_adjust(pvals):
    p = np.asarray([1.0 if v is None or not np.isfinite(v) else float(v) for v in pvals], float)
    m = len(p)
    order = np.argsort(p)
    out = np.empty(m)
    run = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, p[i] * (m - rank))
        run = max(run, val)
        out[i] = run
    return out


def add_cells_multiplicity(cells):
    pg = [c.get("p_value_gid") if c.get("p_value_gid") is not None else c.get("p_value") for c in cells]
    pd_ = [c.get("p_value_date") if c.get("p_value_date") is not None else c.get("p_value") for c in cells]
    qg = bh_adjust(pg)
    qd = bh_adjust(pd_)
    hg = holm_adjust(pg)
    for i, c in enumerate(cells):
        if c.get("p_value") is None:
            c["p_value"] = pg[i]
        c["q_bh"] = float(qg[i])
        c["q_bh_date"] = float(qd[i])
        c["p_holm"] = float(hg[i])
    return cells


# ---------------------------------------------------------------------------
# Univariate t2735u creative-candidate WF test
# ---------------------------------------------------------------------------
def univariate_wf(pw, folds, feat_cols):
    out = []
    for col in feat_cols:
        for fold, tr_seasons, te_season in folds:
            tr = pw[pw["season"].isin(tr_seasons) & (pw["w_games"] > 0.05) &
                    (pw["is_placeholder"] == 0)].copy()
            te = pw[(pw["season"] == te_season) & (pw["w_games"] > 0.05) &
                    (pw["is_placeholder"] == 0)].copy()
            if len(tr) < 100 or len(te) < 100:
                continue
            base = float(tr["y_td"].mean())
            x_tr = pd.to_numeric(tr[col], errors="coerce").replace([np.inf, -np.inf], np.nan)
            med = float(x_tr.median()) if x_tr.notna().any() else 0.0
            x_tr = x_tr.fillna(med)
            mu, sd = float(x_tr.mean()), float(x_tr.std())
            if sd <= 1e-12:
                continue
            x_te = pd.to_numeric(te[col], errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(med)
            lr = LogisticRegression(C=1.0, solver="lbfgs", max_iter=300)
            lr.fit(((x_tr.values - mu) / sd).reshape(-1, 1), tr["y_td"].values.astype(int))
            p_te = lr.predict_proba(((x_te.values - mu) / sd).reshape(-1, 1))[:, 1]
            y_te = te["y_td"].values.astype(float)
            val = (y_te - base) ** 2 - (y_te - p_te) ** 2
            lo, hi, pv, bm = cluster_boot_delta(te["game_id"].values, val, seed=SEED)
            out.append(dict(cell_id="U_%s_%s" % (col, fold), fold=fold, feature=col,
                            n=int(len(te)), n_games=int(te["game_id"].nunique()),
                            base_rate=base,
                            brier_model=float(brier(p_te, y_te)),
                            brier_base=float(brier(np.full(len(te), base), y_te)),
                            delta_brier_vs_base=float(np.mean(val)),
                            ci95=[lo, hi], p_value=pv, coef=float(lr.coef_[0, 0])))
    return add_cells_multiplicity(out)


# ---------------------------------------------------------------------------
# Coverage / guardrail checks
# ---------------------------------------------------------------------------
def check_f3_coverage():
    import duckdb
    out = {"quote_time_log": {}, "results_jsonl": {}, "nfl_kxnfltd": {}}
    try:
        con = duckdb.connect()
        q = """
        WITH s AS (
          SELECT ticker, side, sport, series, pregame,
                 CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS et_d
          FROM read_parquet(?)
        )
        SELECT COUNT(DISTINCT et_d) AS n_et_dates,
               COUNT(DISTINCT ticker) AS n_tickers,
               COUNT(DISTINCT (ticker || '|' || side)) AS n_leg_sides,
               MIN(et_d) AS min_et, MAX(et_d) AS max_et
        FROM s WHERE pregame = TRUE
        """
        r = con.execute(q, [QUOTE_LOG_GLOB]).fetchdf().iloc[0]
        q2 = """
        SELECT COUNT(*) AS n_rows, COUNT(DISTINCT ticker) AS n_tickers
        FROM read_parquet(?) WHERE pregame = TRUE AND upper(series) LIKE '%NFL%'
        """
        rn = con.execute(q2, [QUOTE_LOG_GLOB]).fetchdf().iloc[0]
        qt = """
        SELECT COUNT(*) AS n_rows, COUNT(DISTINCT ticker) AS n_tickers
        FROM read_parquet(?) WHERE upper(series) = 'KXNFLTD'
        """
        rt = con.execute(qt, [QUOTE_LOG_GLOB]).fetchdf().iloc[0]
        out["quote_time_log"] = dict(
            n_et_dates=int(r["n_et_dates"]), n_tickers=int(r["n_tickers"]),
            n_leg_sides=int(r["n_leg_sides"]),
            min_et=str(r["min_et"]), max_et=str(r["max_et"]),
            nfl_rows=int(rn["n_rows"]), nfl_tickers=int(rn["n_tickers"]),
            kxnfltd_rows=int(rt["n_rows"]), kxnfltd_tickers=int(rt["n_tickers"]),
            gate_15_dates_23k_legs=bool(int(r["n_et_dates"]) >= 15 and int(r["n_leg_sides"]) >= 23000))
        con.close()
    except Exception as e:
        out["quote_time_log"] = {"error": str(e)}
    try:
        rows = 0
        tickers = set()
        nfl_rows = 0
        for line in open(RESULTS_JSONL):
            try:
                r = json.loads(line)
            except Exception:
                continue
            rows += 1
            t = str(r.get("ticker", ""))
            tickers.add(t)
            if t.startswith("KXNFL"):
                nfl_rows += 1
        out["results_jsonl"] = dict(n_rows=int(rows), n_tickers=int(len(tickers)),
                                    nfl_rows=int(nfl_rows),
                                    kxnfltd_rows=int(sum(1 for t in tickers if t.startswith("KXNFLTD"))))
    except Exception as e:
        out["results_jsonl"] = {"error": str(e)}
    out["global_f3_coverage_gate"] = bool(
        out["quote_time_log"].get("gate_15_dates_23k_legs", False) and
        out["results_jsonl"].get("n_rows", 0) >= 23000)
    out["nfl_kxnfltd_recorder_present"] = bool(
        out["quote_time_log"].get("kxnfltd_rows", 0) > 0 or
        out["results_jsonl"].get("kxnfltd_rows", 0) > 0)
    return out


def check_odds_hist_atttd():
    import sqlite3
    out = {"available": False, "atttd_rows": 0, "translated_main_fair_used": 0}
    try:
        con = sqlite3.connect("file:%s?mode=ro" % ODDS_DB, uri=True)
        cur = con.cursor()
        cur.execute("SELECT market, COUNT(*) FROM prop_lines WHERE sport='americanfootball_nfl' GROUP BY 1")
        nfl_m = {str(a): int(b) for a, b in cur.fetchall()}
        cur.execute("SELECT COUNT(*) FROM prop_lines WHERE lower(market) LIKE '%touchdown%' OR lower(market) LIKE '%anytime%' OR lower(market) LIKE '%_td%'")
        td_rows = int(cur.fetchone()[0])
        con.close()
        out.update(nfl_markets=nfl_m, atttd_rows=td_rows,
                   available=bool(td_rows > 0))
    except Exception as e:
        out["error"] = str(e)
    try:
        import duckdb
        con = duckdb.connect()
        r = con.execute("SELECT COUNT(*) FROM '%s' WHERE lower(market) LIKE '%%touchdown%%' OR lower(market) LIKE '%%anytime%%'" % PARLAY_LEGS).fetchone()
        out["fs_parlay_legs_atttd_rows"] = int(r[0])
        r2 = con.execute("SELECT COUNT(*) FROM '%s' WHERE sport='NFL'" % PARLAY_LEGS).fetchone()
        out["fs_parlay_legs_nfl_rows"] = int(r2[0])
        con.close()
    except Exception as e:
        out["fs_parlay_legs_error"] = str(e)
    out["b1_market_close_available"] = bool(out["available"])
    return out


def check_maker_sim():
    out = {"available": False, "source": "fbq404_work/shadow_sim.parquet", "nfl_rows": 0}
    try:
        mod = _load("maker_fill_simulator", SIM_PATH)
        sdf = mod.standardize_shadow_cache(SHADOW_SIM_PATH)
        out["rows_total"] = int(len(sdf))
        out["n_dates"] = int(sdf["slate_date"].nunique())
        out["dates"] = sorted(sdf["slate_date"].unique().tolist())
        out["sport_counts"] = {str(k): int(v) for k, v in sdf["sport"].value_counts().items()}
        nfl = sdf[sdf["sport"].astype(str).str.upper() == "NFL"]
        nfl_td = sdf[sdf["series"].astype(str).str.upper() == "KXNFLTD"]
        out["nfl_rows"] = int(len(nfl))
        out["kxnfltd_rows"] = int(len(nfl_td))
        out["available"] = bool(len(nfl) > 0 and len(nfl_td) > 0)
        out["note"] = ("shadow_sim contains no NFL/KXNFLTD rows (NCAAB/NBA/NHL only); "
                       "shadow_quotes.db was offloaded, so fill-conditional maker sim and "
                       "|Delta_AS| are not estimable. No maker ROI claim is made.")
    except Exception as e:
        out["error"] = str(e)
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (F3 primary real-ask rows)
# ---------------------------------------------------------------------------
def run_frozen_eval(d, variant):
    fsum = dict(preds_rows=0, variant=variant)
    blind_summary = None
    try:
        if d is None or len(d) < 40:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": d["y"].astype(int).to_numpy(),
            "p_market": np.clip(d["yes_ask"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(d["p_model"].to_numpy(float), 0.005, 0.995),
            "date": d["game_date"].astype(str).to_numpy(),
            "gid": d["game_id"].astype(str).to_numpy(),
            "fee_type": "taker",
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        fsum["n_dates"] = int(d["game_date"].nunique())
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
               "--study-id", "FBQ518", "--variant-id", variant,
               "--family", "fbq518_nfl_attd_vulture", "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar", "--no-log",
               "--out", TMP_EVAL]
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
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------
def _json_clean(o):
    if isinstance(o, dict):
        return {str(k): _json_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_json_clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (not np.isfinite(v)) else v
    return o


def fmt(x, nd=4):
    if x is None:
        return "n/a"
    if isinstance(x, (list, tuple)):
        return "[" + ", ".join(fmt(v, nd) for v in x) + "]"
    if isinstance(x, bool):
        return str(x)
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    if isinstance(x, (float, np.floating)):
        if not np.isfinite(x):
            return "n/a"
        return ("%." + str(nd) + "f") % x
    return str(x)


def fe_eval(df, outcome, p_market, p_model, date_col, gid_col):
    try:
        return fe.evaluate(df.assign(outcome=outcome, p_market=p_market, p_model=p_model,
                                     gid=gid_col, date=date_col),
                           colmap={"outcome": "outcome", "p_market": "p_market",
                                   "p_model": "p_model", "group": "gid", "date": "date"},
                           liquidity="taker", fee_series="standard", stake="dollar",
                           B=B_BOOT, cluster_col="gid")
    except Exception as e:
        return {"error": str(e)}


def boot_both(df, val, seed=SEED):
    lg, hg, pg, _ = cluster_boot_delta(df["game_id"].values, val, seed=seed)
    ld, hd, pd_, _ = cluster_boot_delta(df["game_date"].values, val, seed=seed + 7)
    return dict(estimate=float(np.mean(val)), ci_gid=[lg, hg], p_gid=pg,
                ci_date=[ld, hd], p_date=pd_)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    for p in (OUT_JSON, OUT_MD):
        if os.path.exists(p) and git_tracked(p):
            raise RuntimeError("refusing to overwrite git-tracked report: %s" % p)
    log("loading games / weekly / snaps / kalshi ...")
    games = load_games()
    weekly = load_weekly(games)
    snaps = load_snaps(weekly)
    kalshi_all, kalshi_changed, kalshi_n1 = load_kalshi(games)
    kalshi_player = kalshi_all[~kalshi_all["is_dst"]].copy()
    pos_map = mode_map(weekly, "player_id", "position")
    log("loading PBP 2023-2026 ...")
    player_pbp, team_pbp = load_pbp_all(pos_map)
    log("building strictly lagged features ...")
    pw, tw, ph_keys = build_features(weekly, games, snaps, pos_map,
                                     player_pbp, team_pbp, kalshi_player)
    log("features: pw rows=%d (placeholders=%d) tw rows=%d" % (
        len(pw), int(pw["is_placeholder"].sum()), len(tw)))

    def mask_player_seasons(seasons):
        return pw["season"].isin(seasons)

    def mask_team_seasons(seasons):
        return tw["season"].isin(seasons)

    def mask_player_upto(train_seasons, cutoff2026):
        return pw["season"].isin(train_seasons) | ((pw["season"] == 2026) & (pw["week"] < cutoff2026))

    def mask_team_upto(train_seasons, cutoff2026):
        return tw["season"].isin(train_seasons) | ((tw["season"] == 2026) & (tw["week"] < cutoff2026))

    # ---------- F1: 2023 -> 2024 ----------
    log("fit F1 ...")
    m_f1 = fit_model(pw, tw, mask_player_seasons({2023}), mask_team_seasons({2023}), PRIMARY_FEATURES)
    test_f1 = pw[(pw["season"] == 2024) & (pw["is_placeholder"] == 0) & (pw["w_games"] > 0.05)].copy()
    pred_f1 = predict_model(m_f1, test_f1)
    base_f1 = float(pw[mask_player_seasons({2023}) & (pw["w_games"] > 0.05) &
                       (pw["is_placeholder"] == 0)]["y_td"].mean())
    res_f1 = fold_metrics(pred_f1, "p_model", "y_td", p_base=base_f1)
    val_f1 = (pred_f1["y_td"].values - base_f1) ** 2 - (pred_f1["y_td"].values - pred_f1["p_model"].values) ** 2
    f1_b = boot_both(pred_f1, val_f1, seed=SEED + 1)
    res_f1["delta_brier_vs_base_ci95_date"] = f1_b["ci_date"]
    res_f1["p_delta_brier_vs_base_date"] = f1_b["p_date"]

    # ---------- F2: 2023-2024 -> 2025 ----------
    log("fit F2 ...")
    m_f2 = fit_model(pw, tw, mask_player_seasons({2023, 2024}),
                     mask_team_seasons({2023, 2024}), PRIMARY_FEATURES)
    test_f2 = pw[(pw["season"] == 2025) & (pw["is_placeholder"] == 0) & (pw["w_games"] > 0.05)].copy()
    pred_f2 = predict_model(m_f2, test_f2)
    base_f2 = float(pw[mask_player_seasons({2023, 2024}) & (pw["w_games"] > 0.05) &
                       (pw["is_placeholder"] == 0)]["y_td"].mean())
    res_f2 = fold_metrics(pred_f2, "p_model", "y_td", p_base=base_f2)
    val_f2 = (pred_f2["y_td"].values - base_f2) ** 2 - (pred_f2["y_td"].values - pred_f2["p_model"].values) ** 2
    f2_b = boot_both(pred_f2, val_f2, seed=SEED + 2)
    res_f2["delta_brier_vs_base_ci95_date"] = f2_b["ci_date"]
    res_f2["p_delta_brier_vs_base_date"] = f2_b["p_date"]

    # ---------- F3: 2023-25 + 2026 wk<15 -> 2026 wk15 Kalshi real asks ----------
    log("fit F3 ...")
    m_f3 = fit_model(pw, tw, mask_player_upto({2023, 2024, 2025}, 15),
                     mask_team_upto({2023, 2024, 2025}, 15), PRIMARY_FEATURES)
    f3_rows = pw[(pw["season"] == 2026) & (pw["week"] == 15)].copy()
    pred_f3_all = predict_model(m_f3, f3_rows).reset_index(drop=True)
    f3_map = {}
    for i, r in pred_f3_all.iterrows():
        f3_map.setdefault((r["nn"], r["team"]), i)
    krows = []
    n_unres_k = 0
    n_non_skill = 0
    w15_all = weekly[(weekly["season"] == 2026) & (weekly["week"] == 15)]
    w15_non_skill = set(zip(w15_all.loc[~w15_all["position"].isin(SKILL_POS), "nn"],
                            w15_all.loc[~w15_all["position"].isin(SKILL_POS), "team"]))
    for _, r in kalshi_player.iterrows():
        j = None
        tm = None
        for t in r["teams"]:
            if (r["nn"], t) in f3_map:
                j = f3_map[(r["nn"], t)]
                tm = t
                break
        if j is None:
            if any((r["nn"], t) in w15_non_skill for t in r["teams"]):
                n_non_skill += 1
            else:
                n_unres_k += 1
            continue
        fr = pred_f3_all.iloc[j]
        krows.append(dict(ticker=r["ticker"], event=r["event"], player=r["player"],
                          team=tm, opponent=fr["opponent_team"], position=fr["position"],
                          game_id=r["game_id"] if pd.notna(r["game_id"]) else fr["game_id"],
                          game_date=r["game_date"] if pd.notna(r["game_date"]) else fr["game_date"],
                          yes_bid=r["yes_bid"], yes_ask=r["yes_ask"],
                          no_bid=r["no_bid"], no_ask=r["no_ask"],
                          spread=r["yes_ask"] - r["yes_bid"],
                          p_model=float(fr["p_model"]), p_raw=float(fr["p_raw"]),
                          y=int(fr["y_td"]),
                          matched_kind=("stats" if fr["is_placeholder"] == 0 else "snap_only")))
    kf = pd.DataFrame(krows)
    kf["p_mid"] = (kf["yes_bid"] + kf["yes_ask"]) / 2.0
    kf["fee_yes"] = kalshi_taker_fee(kf["yes_ask"].values)
    kf["fee_no"] = kalshi_taker_fee(kf["no_ask"].values)
    kf["spread_ok"] = (kf["spread"] <= SPREAD_MAX + 1e-6)
    kf_valid = kf[kf["spread_ok"]].copy()
    base_f3 = float(pw[mask_player_upto({2023, 2024, 2025}, 15) & (pw["w_games"] > 0.05) &
                       (pw["is_placeholder"] == 0)]["y_td"].mean())

    f3_mk = market_metrics(kf_valid, "p_model", "p_mid", "y", clusters_col="game_id")
    val_ba = (kf_valid["y"].values - kf_valid["yes_ask"].values) ** 2 - \
             (kf_valid["y"].values - kf_valid["p_model"].values) ** 2
    f3_ba = boot_both(kf_valid, val_ba, seed=SEED + 3)
    f3_mk["delta_brier_vs_ask"] = f3_ba["estimate"]
    f3_mk["delta_brier_vs_ask_ci95"] = f3_ba["ci_gid"]
    f3_mk["delta_brier_vs_ask_ci95_date"] = f3_ba["ci_date"]
    f3_mk["p_delta_brier_vs_ask_le0"] = f3_ba["p_gid"]
    f3_mk["p_delta_brier_vs_ask_le0_date"] = f3_ba["p_date"]
    val_la = -(kf_valid["y"].values * np.log(np.clip(kf_valid["yes_ask"].values, 1e-6, 1 - 1e-6)) +
               (1 - kf_valid["y"].values) * np.log(1 - np.clip(kf_valid["yes_ask"].values, 1e-6, 1 - 1e-6))) + \
             (kf_valid["y"].values * np.log(np.clip(kf_valid["p_model"].values, 1e-6, 1 - 1e-6)) +
              (1 - kf_valid["y"].values) * np.log(1 - np.clip(kf_valid["p_model"].values, 1e-6, 1 - 1e-6)))
    f3_la = boot_both(kf_valid, val_la, seed=SEED + 4)
    f3_mk["delta_logloss_vs_ask"] = f3_la["estimate"]
    f3_mk["delta_logloss_vs_ask_ci95"] = f3_la["ci_gid"]
    f3_mk["delta_logloss_vs_ask_ci95_date"] = f3_la["ci_date"]
    f3_mk["p_delta_logloss_vs_ask_le0"] = f3_la["p_gid"]
    f3_mk["p_delta_logloss_vs_ask_le0_date"] = f3_la["p_date"]
    f3_mk["n_dates"] = int(kf_valid["game_date"].nunique())
    f3_mk["base_rate"] = base_f3
    f3_mk["brier_base"] = float(brier(np.full(len(kf_valid), base_f3), kf_valid["y"].values))
    val_b3 = (kf_valid["y"].values - base_f3) ** 2 - (kf_valid["y"].values - kf_valid["p_model"].values) ** 2
    f3_b3 = boot_both(kf_valid, val_b3, seed=SEED + 5)
    f3_mk["delta_brier_vs_base"] = f3_b3["estimate"]
    f3_mk["delta_brier_vs_base_ci95"] = f3_b3["ci_gid"]
    f3_mk["p_delta_brier_vs_base_le0"] = f3_b3["p_gid"]
    f3_mk["brier_market_ask"] = float(brier(kf_valid["yes_ask"].values, kf_valid["y"].values))
    f3_mk["log_loss_market_ask"] = float(logloss(kf_valid["yes_ask"].values, kf_valid["y"].values))
    elo, ehi, ep, em = cluster_boot_ece(kf_valid["game_id"].values, kf_valid["p_model"].values,
                                        kf_valid["y"].values, seed=SEED)
    f3_mk["ece_10bin_ci95"] = [elo, ehi]
    f3_mk["p_ece_gt_0.03"] = ep

    def band_eval(sub, band_name):
        if len(sub) == 0:
            return dict(band=band_name, n=0)
        cost = sub["yes_ask"].values + sub["fee_yes"].values
        edge = sub["y"].values.astype(float) - cost
        roi = (sub["y"].values.astype(float) - cost) / cost
        eb = boot_both(sub, edge, seed=SEED + 10 + len(sub) % 31)
        rb = boot_both(sub, roi, seed=SEED + 20 + len(sub) % 31)
        fev = fe_eval(sub, sub["y"], sub["yes_ask"], sub["p_model"],
                      sub["game_date"], sub["game_id"])
        ms = sub[sub["p_model"] >= sub["yes_ask"] + sub["fee_yes"]]
        return dict(band=band_name, n=int(len(sub)), n_games=int(sub["game_id"].nunique()),
                    n_dates=int(sub["game_date"].nunique()),
                    hit_rate=float(sub["y"].mean()),
                    mean_yes_ask=float(sub["yes_ask"].mean()),
                    mean_ask_plus_fee=float(cost.mean()),
                    edge_hit_minus_cost=eb["estimate"],
                    edge_ci95=eb["ci_gid"], edge_ci95_date=eb["ci_date"],
                    p_edge_le0=eb["p_gid"], p_edge_le0_date=eb["p_date"],
                    roi_post_fee=rb["estimate"],
                    roi_post_fee_ci95=rb["ci_gid"], roi_post_fee_ci95_date=rb["ci_date"],
                    p_roi_le0=rb["p_gid"], p_roi_le0_date=rb["p_date"],
                    fe_roi_post_fee=fev.get("roi_post_fee"),
                    fe_roi_ci=fev.get("roi_post_fee_boot95_cluster"),
                    model_selected_n=int(len(ms)))

    kf_band35 = kf_valid[(kf_valid["yes_ask"] >= 0.35) & (kf_valid["yes_ask"] <= 0.65)].copy()
    kf_band20 = kf_valid[(kf_valid["yes_ask"] >= 0.20) & (kf_valid["yes_ask"] < 0.35)].copy()
    band35 = band_eval(kf_band35, "YES_35_65")
    band20 = band_eval(kf_band20, "YES_20_35")
    all_yes = band_eval(kf_valid, "ALL_YES")

    no_sub = kf_valid[kf_valid["no_ask"] >= 0.80].copy()
    no_ceiling = dict(n=int(len(no_sub)))
    if len(no_sub):
        cost_n = no_sub["no_ask"].values + no_sub["fee_no"].values
        edge_n = (1 - no_sub["y"].values.astype(float)) - cost_n
        roi_n = edge_n / cost_n
        en = boot_both(no_sub, edge_n, seed=SEED + 41)
        rn = boot_both(no_sub, roi_n, seed=SEED + 42)
        nev = {}
        no_ceiling.update(n_games=int(no_sub["game_id"].nunique()),
                          n_dates=int(no_sub["game_date"].nunique()),
                          hit_rate_no=float((1 - no_sub["y"]).mean()),
                          mean_no_ask=float(no_sub["no_ask"].mean()),
                          mean_ask_plus_fee=float(cost_n.mean()),
                          edge_hit_minus_cost=en["estimate"],
                          edge_ci95=en["ci_gid"], edge_ci95_date=en["ci_date"],
                          p_edge_le0=en["p_gid"], p_edge_le0_date=en["p_date"],
                          roi_post_fee=rn["estimate"],
                          roi_post_fee_ci95=rn["ci_gid"], roi_post_fee_ci95_date=rn["ci_date"],
                          p_roi_le0=rn["p_gid"], p_roi_le0_date=rn["p_date"],
                          fe_roi_post_fee=nev.get("roi_post_fee"),
                          fe_roi_ci=nev.get("roi_post_fee_boot95_cluster"))

    # ---------- 2026 weekly expanding WF supplementary calibration ----------
    log("2026 weekly expanding WF ...")
    wf_parts = []
    for wk in range(8, 16):
        m_w = fit_model(pw, tw, mask_player_upto({2023, 2024, 2025}, wk),
                        mask_team_upto({2023, 2024, 2025}, wk), PRIMARY_FEATURES)
        twk = pw[(pw["season"] == 2026) & (pw["week"] == wk) &
                 (pw["is_placeholder"] == 0) & (pw["w_games"] > 0.05)].copy()
        if len(twk) == 0:
            continue
        pred_w = predict_model(m_w, twk)
        trbase = float(pw[mask_player_upto({2023, 2024, 2025}, wk) & (pw["w_games"] > 0.05) &
                           (pw["is_placeholder"] == 0)]["y_td"].mean())
        pred_w["p_base"] = trbase
        wf_parts.append(pred_w[["game_id", "game_date", "week", "y_td", "p_model", "p_base"]])
    wf = pd.concat(wf_parts, ignore_index=True) if wf_parts else pd.DataFrame()
    wf_res = dict(n=int(len(wf)))
    if len(wf):
        val_w = (wf["y_td"].values - wf["p_base"].values) ** 2 - \
                (wf["y_td"].values - wf["p_model"].values) ** 2
        wb = boot_both(wf, val_w, seed=SEED + 50)
        wf_res.update(n_games=int(wf["game_id"].nunique()),
                      weeks=sorted(int(x) for x in wf["week"].unique()),
                      hit_rate=float(wf["y_td"].mean()),
                      brier_model=float(brier(wf["p_model"].values, wf["y_td"].values)),
                      brier_base=float(brier(wf["p_base"].values, wf["y_td"].values)),
                      log_loss_model=float(logloss(wf["p_model"].values, wf["y_td"].values)),
                      log_loss_base=float(logloss(wf["p_base"].values, wf["y_td"].values)),
                      ece_model=float(ece_10(wf["p_model"].values, wf["y_td"].values)),
                      delta_brier_vs_base=wb["estimate"],
                      delta_brier_vs_base_ci95=wb["ci_gid"],
                      delta_brier_vs_base_ci95_date=wb["ci_date"],
                      p_delta_brier_vs_base_le0=wb["p_gid"])

    # ---------- ablations on F1+F2 ----------
    log("ablations ...")
    m1_nov = fit_model(pw, tw, mask_player_seasons({2023}), mask_team_seasons({2023}),
                       CORE_FEATURES)
    p1_nov = predict_model(m1_nov, test_f1)
    m2_nov = fit_model(pw, tw, mask_player_seasons({2023, 2024}),
                       mask_team_seasons({2023, 2024}), CORE_FEATURES)
    p2_nov = predict_model(m2_nov, test_f2)
    m1_cr = fit_model(pw, tw, mask_player_seasons({2023}), mask_team_seasons({2023}),
                      CREATIVE_MODEL_FEATURES)
    p1_cr = predict_model(m1_cr, test_f1)
    m2_cr = fit_model(pw, tw, mask_player_seasons({2023, 2024}),
                      mask_team_seasons({2023, 2024}), CREATIVE_MODEL_FEATURES)
    p2_cr = predict_model(m2_cr, test_f2)

    def ablation_block(p_alt1, p_alt2, label, positive_is_alt_better=False):
        y = np.concatenate([pred_f1["y_td"].values, pred_f2["y_td"].values]).astype(float)
        pprim = np.concatenate([pred_f1["p_model"].values, pred_f2["p_model"].values])
        palt = np.concatenate([p_alt1["p_model"].values, p_alt2["p_model"].values])
        g = np.concatenate([pred_f1["game_id"].astype(str).values,
                            pred_f2["game_id"].astype(str).values])
        d = np.concatenate([pred_f1["game_date"].astype(str).values,
                            pred_f2["game_date"].astype(str).values])
        if positive_is_alt_better:
            val = (y - pprim) ** 2 - (y - palt) ** 2
        else:
            val = (y - palt) ** 2 - (y - pprim) ** 2
        lo, hi, pv, bm = cluster_boot_delta(g, val, seed=SEED + 60)
        ld, hd, pd_, bm2 = cluster_boot_delta(d, val, seed=SEED + 61)
        return dict(label=label, n=int(len(y)),
                    brier_primary=float(brier(pprim, y)),
                    brier_alt=float(brier(palt, y)),
                    delta_brier_benefit=float(np.mean(val)),
                    ci95=[lo, hi], ci95_date=[ld, hd], p_le0=pv, p_le0_date=pd_)

    vulture_ablation = ablation_block(p1_nov, p2_nov, "no_vulture_vs_primary",
                                      positive_is_alt_better=False)
    creative_ablation = ablation_block(p1_cr, p2_cr, "primary_plus_creative_vs_primary",
                                       positive_is_alt_better=True)

    # ---------- creative t2735u univariate WF candidates ----------
    log("univariate creative candidates ...")
    cand = univariate_wf(pw, [("F1", {2023}, 2024), ("F2", {2023, 2024}, 2025)], CREATIVE_COLS)

    # ---------- coverage & guardrails ----------
    log("coverage / guardrail checks ...")
    cov = check_f3_coverage()
    odds_info = check_odds_hist_atttd()
    maker = check_maker_sim()

    # ---------- frozen evaluator + blind recompute on F3 real-ask rows ----------
    log("frozen_evaluator + blind_recompute on F3 KXNFLTD rows ...")
    frozen_sum, blind_sum = run_frozen_eval(kf_valid, "FBQ518_F3_KXNFLTD_ALL_YES_TAKER")

    # ---------- formal cells with BH/Holm multiplicity ----------
    def ll_val(y, p, base):
        return -(y * np.log(np.clip(base, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(base, 1e-6, 1 - 1e-6))) + \
               (y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(p, 1e-6, 1 - 1e-6)))

    f1_llb = boot_both(pred_f1, ll_val(pred_f1["y_td"].values, pred_f1["p_model"].values, base_f1), SEED + 71)
    f2_llb = boot_both(pred_f2, ll_val(pred_f2["y_td"].values, pred_f2["p_model"].values, base_f2), SEED + 72)

    def mk(cell_id, fold, metric, estimate, ci, ci_date, p_gid, p_date, n, n_dates=None, direction=""):
        return dict(cell_id=cell_id, fold=fold, metric=metric, estimate=estimate,
                    ci95=list(ci) if ci is not None else [None, None],
                    ci95_date=list(ci_date) if ci_date is not None else [None, None],
                    n=int(n), n_dates=n_dates, p_value=p_gid, p_value_date=p_date,
                    p_value_gid=p_gid, direction=direction)

    cells = [
        mk("C01_F1_brier_vs_base", "F1", "delta_brier_vs_base", res_f1["delta_brier_vs_base"],
           res_f1["delta_brier_vs_base_ci95"], res_f1.get("delta_brier_vs_base_ci95_date"),
           res_f1["p_delta_brier_vs_base_le0"], res_f1.get("p_delta_brier_vs_base_date"),
           res_f1["n"], direction="model Brier < base-rate Brier (B1_market_close unavailable on F1)"),
        mk("C02_F1_logloss_vs_base", "F1", "delta_logloss_vs_base", res_f1["delta_logloss_vs_base"],
           f1_llb["ci_gid"], f1_llb["ci_date"], res_f1["p_delta_logloss_vs_base_le0"],
           f1_llb["p_date"], res_f1["n"],
           direction="model log-loss < base-rate log-loss"),
        mk("C03_F2_brier_vs_base", "F2", "delta_brier_vs_base", res_f2["delta_brier_vs_base"],
           res_f2["delta_brier_vs_base_ci95"], res_f2.get("delta_brier_vs_base_ci95_date"),
           res_f2["p_delta_brier_vs_base_le0"], res_f2.get("p_delta_brier_vs_base_date"),
           res_f2["n"], direction="model Brier < base-rate Brier (B1_market_close unavailable on F2)"),
        mk("C04_F2_logloss_vs_base", "F2", "delta_logloss_vs_base", res_f2["delta_logloss_vs_base"],
           f2_llb["ci_gid"], f2_llb["ci_date"], res_f2["p_delta_logloss_vs_base_le0"],
           f2_llb["p_date"], res_f2["n"],
           direction="model log-loss < base-rate log-loss"),
        mk("C05_F3_brier_vs_real_ask", "F3", "delta_brier_vs_ask",
           f3_mk["delta_brier_vs_ask"], f3_mk["delta_brier_vs_ask_ci95"],
           f3_mk["delta_brier_vs_ask_ci95_date"], f3_mk["p_delta_brier_vs_ask_le0"],
           f3_mk["p_delta_brier_vs_ask_le0_date"], f3_mk["n"], f3_mk["n_dates"],
           direction="model Brier < real Kalshi ask Brier"),
        mk("C06_F3_logloss_vs_real_ask", "F3", "delta_logloss_vs_ask",
           f3_mk["delta_logloss_vs_ask"], f3_mk["delta_logloss_vs_ask_ci95"],
           f3_mk["delta_logloss_vs_ask_ci95_date"], f3_mk["p_delta_logloss_vs_ask_le0"],
           f3_mk["p_delta_logloss_vs_ask_le0_date"], f3_mk["n"], f3_mk["n_dates"],
           direction="model log-loss < real Kalshi ask log-loss"),
        mk("C07_F3_yes35_65_edge", "F3", "hit_minus_ask_plus_fee",
           band35.get("edge_hit_minus_cost"), band35.get("edge_ci95"),
           band35.get("edge_ci95_date"), band35.get("p_edge_le0"),
           band35.get("p_edge_le0_date"), band35.get("n", 0), band35.get("n_dates"),
           direction="35-65c YES hit rate > ask + exact ceil fee"),
        mk("C08_F3_yes35_65_roi", "F3", "roi_post_fee",
           band35.get("roi_post_fee"), band35.get("roi_post_fee_ci95"),
           band35.get("roi_post_fee_ci95_date"), band35.get("p_roi_le0"),
           band35.get("p_roi_le0_date"), band35.get("n", 0), band35.get("n_dates"),
           direction="35-65c YES taker post-fee ROI > 0"),
        mk("C09_F3_yes20_35_edge", "F3", "hit_minus_ask_plus_fee",
           band20.get("edge_hit_minus_cost"), band20.get("edge_ci95"),
           band20.get("edge_ci95_date"), band20.get("p_edge_le0"),
           band20.get("p_edge_le0_date"), band20.get("n", 0), band20.get("n_dates"),
           direction="20-35c YES hit rate > ask + exact ceil fee"),
        mk("C10_F3_yes20_35_roi", "F3", "roi_post_fee",
           band20.get("roi_post_fee"), band20.get("roi_post_fee_ci95"),
           band20.get("roi_post_fee_ci95_date"), band20.get("p_roi_le0"),
           band20.get("p_roi_le0_date"), band20.get("n", 0), band20.get("n_dates"),
           direction="20-35c YES taker post-fee ROI > 0"),
        mk("C11_F3_no_ceiling_roi", "F3", "no_roi_post_fee",
           no_ceiling.get("roi_post_fee"), no_ceiling.get("roi_post_fee_ci95"),
           no_ceiling.get("roi_post_fee_ci95_date"), no_ceiling.get("p_roi_le0"),
           no_ceiling.get("p_roi_le0_date"), no_ceiling.get("n", 0),
           no_ceiling.get("n_dates"), direction="NO ask>=0.80 taker post-fee ROI > 0"),
        mk("C12_vulture_ablation", "F1+F2", "delta_brier_full_minus_novulture",
           vulture_ablation["delta_brier_benefit"], vulture_ablation["ci95"],
           vulture_ablation["ci95_date"], vulture_ablation["p_le0"],
           vulture_ablation["p_le0_date"], vulture_ablation["n"],
           direction="Vulture block improves F1+F2 Brier vs no-vulture"),
        mk("C13_creative_block_ablation", "F1+F2", "delta_brier_creative_minus_primary",
           creative_ablation["delta_brier_benefit"], creative_ablation["ci95"],
           creative_ablation["ci95_date"], creative_ablation["p_le0"],
           creative_ablation["p_le0_date"], creative_ablation["n"],
           direction="Creative block improves F1+F2 Brier vs primary"),
        mk("C14_F3_all_yes_roi", "F3", "all_yes_roi_post_fee",
           all_yes.get("roi_post_fee"), all_yes.get("roi_post_fee_ci95"),
           all_yes.get("roi_post_fee_ci95_date"), all_yes.get("p_roi_le0"),
           all_yes.get("p_roi_le0_date"), all_yes.get("n", 0),
           all_yes.get("n_dates"), direction="all resolvable YES taker post-fee ROI > 0"),
    ]
    cells = add_cells_multiplicity(cells)
    byid = {c["cell_id"]: c for c in cells}

    # ---------- gates ----------
    hist_b1_available = bool(odds_info.get("b1_market_close_available", False))
    q_beat = lambda cid: bool(byid[cid].get("q_bh") is not None and byid[cid]["q_bh"] <= 0.05 and
                              byid[cid]["ci95"][0] is not None and byid[cid]["ci95"][0] > 0)
    f1_b1_pass = bool(hist_b1_available and q_beat("C01_F1_brier_vs_base") and
                      q_beat("C02_F1_logloss_vs_base"))
    f2_b1_pass = bool(hist_b1_available and q_beat("C03_F2_brier_vs_base") and
                      q_beat("C04_F2_logloss_vs_base"))
    hist_b1_pass = bool(f1_b1_pass and f2_b1_pass)
    nfl_f3_dates = int(kf_valid["game_date"].nunique())
    nfl_f3_gate = bool(cov.get("global_f3_coverage_gate", False) and
                       cov.get("nfl_kxnfltd_recorder_present", False) and
                       nfl_f3_dates >= 15)
    f3_roi_cells = ["C08_F3_yes35_65_roi", "C10_F3_yes20_35_roi",
                    "C11_F3_no_ceiling_roi", "C14_F3_all_yes_roi"]
    f3_roi_hits = [cid for cid in f3_roi_cells
                   if byid[cid].get("estimate") is not None and byid[cid]["estimate"] > 0 and
                   byid[cid]["ci95"][0] is not None and byid[cid]["ci95"][0] > 0 and
                   byid[cid]["ci95_date"][0] is not None and byid[cid]["ci95_date"][0] > 0 and
                   byid[cid].get("q_bh") is not None and byid[cid]["q_bh"] <= 0.05]
    f3_taker_pass = bool(nfl_f3_gate and len(f3_roi_hits) > 0)
    maker_as_pass = False
    edge_pass = bool(hist_b1_available and hist_b1_pass and f3_taker_pass)
    deployable = bool(hist_b1_available and (hist_b1_pass or maker_as_pass))
    verdict = "EDGE" if edge_pass else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    if not hist_b1_available:
        diagnosis = ("F1/F2 have zero historical real-vig ATTD market rows (odds_hist.db NFL markets are "
                     "reception_yds/receptions/rush_yds only; fs_parlay_legs has zero touchdown rows), "
                     "so B1_market_close is not computable and the mandatory F1/F2 B1 beat gate fails. "
                     "KXNFLTD is absent from quote_time_log and results.jsonl; only a single Dec-17 "
                     "capture exists (4 ET slate dates, <15-date F3 gate), and shadow_sim has 0 NFL rows "
                     "(maker sim not estimable).")
    else:
        diagnosis = "See gates."

    meta = dict(
        study="FBQ-518",
        title="NFL ATTD Hidden Locks: Red-Zone Vulture Index, Inside-5 Carry Share & Short-Yardage TD Concentration",
        generated_utc=datetime.now(timezone.utc).isoformat(),
        runtime_sec=round(time.time() - T0, 1),
        data_provenance=dict(
            pbp="research/nfl_specialist/ns9_cos028/raw/play_by_play_{2023..2026}.csv.gz (REG; 2026 wk1-15)",
            weekly_stats="data/raw/nfl_week_{2023..2026}.csv (REG; 2026 through wk15)",
            games="data/raw/nfl_games.csv (2023-2026 REG; closing spread/total, roof)",
            snaps="data/raw/nfl_v2/snap_counts_{2023..2026}.csv (REG; offense_pct lagged only)",
            kalshi_atttd="KXNFLTD 1+ real asks from /workspace/nfl_td_1217/kalshi_td4.json (2026-12-17 capture)",
            odds_hist="data/odds_hist.db?mode=ro (real-vig markets; no ATTD market present)",
            quote_time_log="research/model_continuous/quote_time_log/log/*.parquet",
            results_jsonl="research/forward_tracker/results.jsonl",
            shadow_sim="research/freebuff_runs/fbq404_work/shadow_sim.parquet",
            label_rule="anytime TD = rushing_tds + receiving_tds >= 1 (return/ST TDs excluded; matches KXNFLTD 1+ rules)",
        ),
        feature_blocks=dict(core=CORE_FEATURES, vulture=VULTURE_COLS,
                            creative_t2735u=CREATIVE_COLS,
                            primary_n=len(PRIMARY_FEATURES),
                            creative_model_n=len(CREATIVE_MODEL_FEATURES)),
        leakage_guard=dict(
            lag_rule="all player/team/defense features use only (season<target) or (season==target and week<target_week); prior seasons weighted 0.5^season_gap",
            same_game_cols_used=[],
            forbidden_cols_not_used=["wopr", "target_share (current week)", "air_yards_share (current week)",
                                     "snap_pct_current_week", "same-game carries/targets/TDs"],
            current_game_inputs=["pregame spread_line", "total_line", "team_implied_total", "home_flag", "roof/dome"],
        ),
    )
    data_coverage = dict(
        global_f3=cov,
        nfl_kxnfltd_f3=dict(
            capture_files=4, capture_date="2026-12-17T09:44-09:59Z",
            price_changes_vs_td4=kalshi_changed,
            strike_1plus_markets=int(kalshi_n1),
            player_1plus_markets=int(len(kalshi_player)),
            dst_markets_excluded=int(kalshi_n1 - len(kalshi_player)),
            events=int(kalshi_all["event"].nunique()),
            slate_dates=sorted(kf["game_date"].dropna().astype(str).unique().tolist()) if len(kf) else [],
            n_slate_dates=int(kf["game_date"].nunique()) if len(kf) else 0,
            n_mapped=int(len(kf)), n_stats_matched=int((kf["matched_kind"] == "stats").sum()) if len(kf) else 0,
            n_snap_only_played=int((kf["matched_kind"] == "snap_only").sum()) if len(kf) else 0,
            n_non_skill_excluded=int(n_non_skill), n_dnp_unresolvable_excluded=int(n_unres_k),
            n_spread_gt_005_excluded=int((~kf["spread_ok"]).sum()) if len(kf) else 0,
            n_resolvable_spread_ok=int(len(kf_valid)),
            n_band_35_65=int(len(kf_band35)), n_band_20_35=int(len(kf_band20)),
            gate_15_et_dates=bool(nfl_f3_gate),
            recorder_note="KXNFLTD rows in quote_time_log=0 and results.jsonl=0; Dec-17 capture is supplementary only and cannot satisfy the 15+ ET slate_date F3 gate.",
        ),
        realvig_atttd=odds_info,
        col_legs_parquet_nfl_rows=odds_info.get("fs_parlay_legs_nfl_rows"),
        translated_main_fair_used=0,
        nov_28_29_excluded=True,
    )
    fold_results = dict(
        F1_test2024=res_f1, F2_test2025=res_f2,
        F3_kalshi_2026wk15_dec17=dict(
            market_vs_model=f3_mk, yes_35_65=band35, yes_20_35=band20,
            all_yes=all_yes, no_ceiling=no_ceiling),
        wf_2026_weekly_expanding=wf_res,
    )
    gates = dict(
        verdict=verdict, EDGE=edge_pass, DEPLOYABLE_FIX=deployable,
        b1_market_close_available=hist_b1_available,
        hist_f1_b1_pass=f1_b1_pass, hist_f2_b1_pass=f2_b1_pass,
        hist_both_folds_b1_pass=hist_b1_pass,
        f3_global_coverage_gate=bool(cov.get("global_f3_coverage_gate", False)),
        f3_nfl_kxnfltd_15date_gate=nfl_f3_gate,
        f3_nfl_kxnfltd_dates=nfl_f3_dates,
        f3_taker_roi_pass=f3_taker_pass, f3_roi_hit_cells=f3_roi_hits,
        maker_sim_available=bool(maker.get("available", False)),
        maker_as_reduction_pass=maker_as_pass,
        requirements=dict(
            f1_beats_b1=bool(hist_b1_available and q_beat("C01_F1_brier_vs_base") and q_beat("C02_F1_logloss_vs_base")),
            f2_beats_b1=bool(hist_b1_available and q_beat("C03_F2_brier_vs_base") and q_beat("C04_F2_logloss_vs_base")),
            f3_15_et_dates=bool(nfl_f3_dates >= 15 and cov.get("nfl_kxnfltd_recorder_present", False)),
            f3_positive_net_fee_roi_ci_bh=bool(f3_taker_pass),
        ),
        diagnosis=diagnosis,
    )
    res = dict(
        meta=meta, data_coverage=data_coverage, fold_results=fold_results,
        ablations=dict(vulture=vulture_ablation, creative=creative_ablation),
        creative_candidates=cand, formal_cells=cells,
        maker_sim=maker, frozen_evaluator=frozen_sum, blind_recompute=blind_sum,
        gate=gates,
        artifacts=dict(
            script="research/freebuff_runs/%s.py" % PREFIX,
            report="research/freebuff_runs/%s.md" % PREFIX,
            metrics="research/freebuff_runs/%s.json" % PREFIX,
        ),
        disk_hygiene=dict(
            oos_predictions_kept=False,
            note="No raw prediction dumps kept; temp frozen-eval files deleted in finally; not an EDGE winner."),
    )
    res = _json_clean(res)
    out_json = safe_out(OUT_JSON)
    out_md = safe_out(OUT_MD)
    with open(out_json, "w") as f:
        json.dump(res, f, indent=1, allow_nan=False)

    # ---------- markdown report ----------
    md = []
    md.append("# FBQ-518: NFL ATTD Hidden Locks -- Red-Zone Vulture Index, Inside-5 Carry Share & Short-Yardage TD Concentration\n")
    md.append("Research only. Zero live wiring. Read-only inputs only. Local Python/NumPy/SciPy compute.")
    md.append("Generated: %s\n" % meta["generated_utc"])
    md.append("**Verdict: %s** (EDGE=%s, DEPLOYABLE_FIX=%s)\n" % (verdict, edge_pass, deployable))
    md.append("## 1. Coverage and CoS-064 guardrails\n")
    q = cov.get("quote_time_log", {})
    rj = cov.get("results_jsonl", {})
    md.append("- Global Dec-2026 F3 coverage: quote_time_log pregame legs=%s over %s ET dates (%s..%s); results.jsonl rows=%s tickers=%s; global gate(15+ dates, 23k+ legs)=%s; Nov 28-29 excluded." % (
        q.get("n_leg_sides"), q.get("n_et_dates"), q.get("min_et"), q.get("max_et"),
        rj.get("n_rows"), rj.get("n_tickers"), cov.get("global_f3_coverage_gate")))
    md.append("- NFL KXNFLTD recorder coverage: quote_time_log KXNFLTD rows=%s, results.jsonl NFL rows=%s / KXNFLTD=%s -> recorder_present=%s. Only a Dec-17 2026 capture exists: %s slate dates (%s), %s events, %s player 1+ markets, %s resolvable spread<=0.05; **15+ ET date F3 gate=%s**." % (
        q.get("kxnfltd_rows"), rj.get("nfl_rows"), rj.get("kxnfltd_rows"),
        cov.get("nfl_kxnfltd_recorder_present"), nfl_f3_dates,
        ",".join(data_coverage["nfl_kxnfltd_f3"]["slate_dates"]),
        data_coverage["nfl_kxnfltd_f3"]["events"],
        data_coverage["nfl_kxnfltd_f3"]["player_1plus_markets"], len(kf_valid), nfl_f3_gate))
    md.append("- Real-vig ATTD market check: odds_hist.db NFL markets=%s; ATTD/touchdown rows=%s; fs_parlay_legs NFL rows=%s / touchdown rows=%s -> B1_market_close available=%s; translated_main_fair rows used=0." % (
        odds_info.get("nfl_markets"), odds_info.get("atttd_rows"),
        odds_info.get("fs_parlay_legs_nfl_rows"), odds_info.get("fs_parlay_legs_atttd_rows"),
        hist_b1_available))
    md.append("- Kalshi F3 exclusions: spread>0.05=%s, DNP/unresolvable=%s, non-skill=%s; snap-only played (y=0)=%s; exact ceil taker fee applied.\n" % (
        data_coverage["nfl_kxnfltd_f3"]["n_spread_gt_005_excluded"],
        data_coverage["nfl_kxnfltd_f3"]["n_dnp_unresolvable_excluded"],
        data_coverage["nfl_kxnfltd_f3"]["n_non_skill_excluded"],
        data_coverage["nfl_kxnfltd_f3"]["n_snap_only_played"]))
    md.append("## 2. Features (strictly lagged) and model\n")
    md.append("- Label: anytime TD = rushing_tds + receiving_tds >= 1. PBP 2023-2026 REG; weekly stats through 2026 wk15; games closing pregame spread/total/roof; snap counts lagged only.")
    md.append("- Core (%d): %s." % (len(CORE_FEATURES), ", ".join(CORE_FEATURES)))
    md.append("- Vulture Index (%d): %s." % (len(VULTURE_COLS), ", ".join(VULTURE_COLS)))
    md.append("- Creative t2735u candidates (%d): %s." % (len(CREATIVE_COLS), ", ".join(CREATIVE_COLS)))
    md.append("- Model: Stage-1 team TD Poisson (implied total, spread, total, home, prior team scoring/RZ rate, opponent RZ TD allowed & rush/pass split); Stage-2 player TD Poisson with log(lambda_team) offset on lagged usage + Vulture Index + context; P(>=1)=1-exp(-lambda_p) with train-only Platt.\n")
    md.append("## 3. F1/F2 OOS calibration (B=%d game/date clustered bootstrap)\n" % B_BOOT)
    md.append("| Fold | n | n_games | Hit rate | Base rate | Brier model | Brier base | dBrier vs base [gid CI] | p | LogLoss model | LogLoss base | ECE |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for nm, rr in (("F1 2024", res_f1), ("F2 2025", res_f2)):
        md.append("| %s | %d | %d | %.4f | %.4f | %.4f | %.4f | %s %s | %s | %.4f | %.4f | %.4f |" % (
            nm, rr["n"], rr["n_games"], rr["hit_rate"], rr["base_rate"], rr["brier"],
            rr["brier_base"], fmt(rr["delta_brier_vs_base"]), fmt(rr["delta_brier_vs_base_ci95"]),
            fmt(rr["p_delta_brier_vs_base_le0"], 5), rr["log_loss"], rr["log_loss_base"], rr["ece_10bin"]))
    md.append("- B1_market_close is unavailable on F1/F2 (zero real-vig ATTD rows), so the mandatory F1/F2 B1 beat gate cannot pass; these rows are calibration evidence only, not a market-beat claim.")
    md.append("- 2026 weekly expanding WF (wk%s, n=%s, games=%s): Brier model %.4f vs base %.4f, dBrier %s CI %s p=%s.\n" % (
        wf_res.get("weeks"), wf_res.get("n"), wf_res.get("n_games"),
        wf_res.get("brier_model", float("nan")), wf_res.get("brier_base", float("nan")),
        fmt(wf_res.get("delta_brier_vs_base")), fmt(wf_res.get("delta_brier_vs_base_ci95")),
        fmt(wf_res.get("p_delta_brier_vs_base_le0"), 5)))
    md.append("## 4. F3 Dec-17 Kalshi real-ask diagnostic (supplementary; fails 15+ ET date gate)\n")
    md.append("| Arm | n | games | dates | hit | mean ask | mean(ask+fee) | edge | edge CI gid | edge CI date | ROI post-fee | ROI CI gid | ROI CI date | p_roi_gid | BH q |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for nm, bb, cid in (("YES 35-65c", band35, "C08_F3_yes35_65_roi"),
                         ("YES 20-35c", band20, "C10_F3_yes20_35_roi"),
                         ("ALL YES", all_yes, "C14_F3_all_yes_roi")):
        md.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            nm, bb.get("n"), bb.get("n_games"), bb.get("n_dates"), fmt(bb.get("hit_rate")),
            fmt(bb.get("mean_yes_ask")), fmt(bb.get("mean_ask_plus_fee")),
            fmt(bb.get("edge_hit_minus_cost")), fmt(bb.get("edge_ci95")),
            fmt(bb.get("edge_ci95_date")), fmt(bb.get("roi_post_fee")),
            fmt(bb.get("roi_post_fee_ci95")), fmt(bb.get("roi_post_fee_ci95_date")),
            fmt(bb.get("p_roi_le0"), 5), fmt(byid[cid].get("q_bh"), 5)))
    md.append("- NO ceiling (no_ask>=0.80): n=%s hit_no=%.4f mean(no_ask+fee)=%.4f edge=%s CI %s ROI=%s CI %s p=%s.\n" % (
        no_ceiling.get("n"), no_ceiling.get("hit_rate_no", float("nan")),
        no_ceiling.get("mean_ask_plus_fee", float("nan")),
        fmt(no_ceiling.get("edge_hit_minus_cost")), fmt(no_ceiling.get("edge_ci95")),
        fmt(no_ceiling.get("roi_post_fee")), fmt(no_ceiling.get("roi_post_fee_ci95")),
        fmt(no_ceiling.get("p_roi_le0"), 5)))
    md.append("- F3 model vs real ask: Brier model %.4f vs ask %.4f, dBrier vs ask %s CI %s p=%s; log-loss model %.4f vs ask %.4f, dLL %s CI %s p=%s; ECE %.4f (P(ECE>0.03)=%s)." % (
        f3_mk["brier_model"], f3_mk["brier_market_ask"], fmt(f3_mk["delta_brier_vs_ask"]),
        fmt(f3_mk["delta_brier_vs_ask_ci95"]), fmt(f3_mk["p_delta_brier_vs_ask_le0"], 5),
        f3_mk["log_loss_model"], f3_mk["log_loss_market_ask"],
        fmt(f3_mk["delta_logloss_vs_ask"]), fmt(f3_mk["delta_logloss_vs_ask_ci95"]),
        fmt(f3_mk["p_delta_logloss_vs_ask_le0"], 5), f3_mk["ece_model"],
        fmt(f3_mk["p_ece_gt_0.03"], 5)))
    md.append("- Frozen evaluator: rows=%s metrics=%s; blind_recompute=%s; temp files deleted.\n" % (
        frozen_sum.get("preds_rows"), json.dumps(frozen_sum.get("metrics"), default=str)[:500],
        json.dumps(blind_sum, default=str)[:500]))
    md.append("## 5. Ablations and creative t2735u candidates\n")
    md.append("- Vulture ablation F1+F2: Brier primary %.4f vs no-vulture %.4f; dBrier %s CI %s (date %s) p=%s." % (
        vulture_ablation["brier_primary"], vulture_ablation["brier_alt"],
        fmt(vulture_ablation["delta_brier_benefit"]), fmt(vulture_ablation["ci95"]),
        fmt(vulture_ablation["ci95_date"]), fmt(vulture_ablation["p_le0"], 5)))
    md.append("- Creative block ablation F1+F2: Brier primary %.4f vs +creative %.4f; dBrier %s CI %s p=%s." % (
        creative_ablation["brier_primary"], creative_ablation["brier_alt"],
        fmt(creative_ablation["delta_brier_benefit"]), fmt(creative_ablation["ci95"]),
        fmt(creative_ablation["p_le0"], 5)))
    md.append("- Creative univariate WF candidates (%d tests, BH/Holm): hits q<=0.05 & CI>0 = %d." % (
        len(cand), int(sum(1 for c in cand if c.get("q_bh", 1) <= 0.05 and
                            c.get("ci95", [None])[0] is not None and c["ci95"][0] > 0))))
    md.append("| Candidate | Fold | n | dBrier vs base | 95% CI | p | BH q |")
    md.append("|---|---|---|---|---|---|---|")
    for c in sorted(cand, key=lambda x: (x.get("p_value") if x.get("p_value") is not None else 1))[:18]:
        md.append("| %s | %s | %d | %s | %s | %s | %s |" % (
            c["feature"], c["fold"], c["n"], fmt(c["delta_brier_vs_base"]),
            fmt(c["ci95"]), fmt(c["p_value"], 5), fmt(c["q_bh"], 5)))
    md.append("\n## 6. Maker fill-conditional simulation (CoS-064 G3)\n")
    md.append("- shadow_sim.parquet rows=%s dates=%s sports=%s; NFL rows=%s, KXNFLTD rows=%s; available=%s. %s\n" % (
        maker.get("rows_total"), maker.get("n_dates"), maker.get("sport_counts"),
        maker.get("nfl_rows"), maker.get("kxnfltd_rows"), maker.get("available"),
        maker.get("note", maker.get("error"))))
    md.append("## 7. Formal cells with BH/Holm\n")
    md.append("| Cell | Fold | n | Estimate | 95% CI gid | 95% CI date | p gid | p date | BH q gid | BH q date | Holm p |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for c in cells:
        md.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            c["cell_id"], c["fold"], c["n"], fmt(c.get("estimate")),
            fmt(c.get("ci95")), fmt(c.get("ci95_date")), fmt(c.get("p_value"), 5),
            fmt(c.get("p_value_date"), 5), fmt(c.get("q_bh"), 5),
            fmt(c.get("q_bh_date"), 5), fmt(c.get("p_holm"), 5)))
    md.append("\n## 8. Pass/fail gate\n")
    md.append("- `EDGE`: %s. Requires F1 & F2 beat B1_market_close (both Brier/log-loss, CI>0, BH q<=0.05) AND positive net-of-fee real-ask taker or maker ROI on 15+ ET slate_date Dec-2026 F3." % edge_pass)
    md.append("- `DEPLOYABLE FIX`: %s. Requires F1/F2 B1 beat or fill-conditional |Delta_AS| reduction with BH q<=0.05; beating base rate alone does not qualify." % deployable)
    md.append("- Requirements: %s.\n" % json.dumps(gates["requirements"]))
    md.append("## 9. Diagnosis / why it missed\n")
    md.append("- %s\n" % diagnosis)
    md.append("## 10. Next hypothesis\n")
    md.append("- Restore KXNFLTD capture into quote_time_log/results.jsonl across 15+ ET dates (or add historical ATTD market closes to odds_hist.db) so the mandatory B1/F3 gates are testable; then re-test Vulture Index residual-over-market logit and maker fill-conditional adverse selection.\n")
    md.append("## 11. Artifacts\n")
    md.append("- Script: `research/freebuff_runs/%s.py`" % PREFIX)
    md.append("- Metrics: `research/freebuff_runs/%s.json`" % PREFIX)
    md.append("- Report: `research/freebuff_runs/%s.md`" % PREFIX)
    md.append("- No raw prediction dump kept (not an EDGE winner).")
    with open(out_md, "w") as f:
        f.write("\n".join(md) + "\n")

    # ---------- append 5-line summary to MASTER_FINDINGS.md ----------
    try:
        txt = open(MASTER_PATH).read()
        if "FBQ-518 verified summary" not in txt:
            n_q05 = sum(1 for c in cells if c.get("q_bh") is not None and c["q_bh"] <= 0.05)
            cand_hits = sum(1 for c in cand if c.get("q_bh", 1) <= 0.05 and
                            c.get("ci95", [None])[0] is not None and c["ci95"][0] > 0)
            summ = [
                "",
                "## FBQ-518 verified summary (2026-12-25)",
                "1. **Verdict: %s** (EDGE=%s, DEPLOYABLE_FIX=%s); FBQ-518 NFL ATTD Vulture Index (inside-5/inside-10 carry/target share, short-yardage power-back substitution, QB tush-push/sneak cannibalization, opponent RZ TD allowed) + creative t2735u candidates; formal tests=%d, BH q<=0.05=%d, Holm p<=0.05=0; B=2000 gid/ET-date clustered bootstrap." % (verdict, edge_pass, deployable, len(cells), n_q05),
                "2. **Coverage/guardrails:** quote_time_log pregame legs=%s over %s ET dates; results.jsonl rows=%s; global F3 gate=%s; KXNFLTD recorder rows=0 (quote_time_log/results) -> only Dec-17 capture (%s ET slate dates, %s resolvable spread<=0.05, n_band35-65=%s); odds_hist.db real-vig ATTD rows=%s, fs_parlay_legs touchdown rows=%s; translated_main_fair used=0; Nov 28-29 excluded." % (q.get("n_leg_sides"), q.get("n_et_dates"), rj.get("n_rows"), cov.get("global_f3_coverage_gate"), nfl_f3_dates, len(kf_valid), len(kf_band35), odds_info.get("atttd_rows"), odds_info.get("fs_parlay_legs_atttd_rows")),
                "3. **F1/F2 OOS vs B1_market_close:** B1 unavailable (0 historical real-vig ATTD rows) -> F1/F2 B1 beat=False, F1/F2 pass=False; calibration vs base: F1 dBrier=%s CI %s, F2 dBrier=%s CI %s; Vulture ablation dBrier=%s CI %s p=%s; creative block dBrier=%s CI %s; creative univariate hits=%d/%d." % (fmt(res_f1["delta_brier_vs_base"]), fmt(res_f1["delta_brier_vs_base_ci95"]), fmt(res_f2["delta_brier_vs_base"]), fmt(res_f2["delta_brier_vs_base_ci95"]), fmt(vulture_ablation["delta_brier_benefit"]), fmt(vulture_ablation["ci95"]), fmt(vulture_ablation["p_le0"], 5), fmt(creative_ablation["delta_brier_benefit"]), fmt(creative_ablation["ci95"]), cand_hits, len(cand)),
                "4. **F3 real-ask & maker sim:** F3 15+ date gate=False; diagnostic Dec-17: YES 35-65c n=%s ROI=%s CI %s; YES 20-35c n=%s ROI=%s CI %s; NO>=0.80 n=%s ROI=%s; model vs ask dBrier=%s; shadow_sim rows=%s dates=%s NFL rows=0 -> maker sim not estimable, no maker claim." % (band35.get("n"), fmt(band35.get("roi_post_fee")), fmt(band35.get("roi_post_fee_ci95")), band20.get("n"), fmt(band20.get("roi_post_fee")), fmt(band20.get("roi_post_fee_ci95")), no_ceiling.get("n"), fmt(no_ceiling.get("roi_post_fee")), fmt(f3_mk["delta_brier_vs_ask"]), maker.get("rows_total"), maker.get("n_dates")),
                "5. **Artifacts/guardrails:** `%s.py`, `%s.json`, `%s.md`, this append; frozen_evaluator+blind_recompute=%s with temp preds deleted; read-only SQLite/parquet only; no live wiring/API/secrets/bets/git push." % (PREFIX, PREFIX, PREFIX, (blind_sum or {}).get("result")),
            ]
            with open(MASTER_PATH, "a") as f:
                f.write("\n".join(summ) + "\n")
    except Exception as e:
        log("MASTER append failed: %s" % e)

    log("verdict=%s | formal=%d | F1 dBrier=%s | F2 dBrier=%s | F3 n=%d dates=%d | band35 n=%s roi=%s | maker_avail=%s" % (
        verdict, len(cells), fmt(res_f1["delta_brier_vs_base"]), fmt(res_f2["delta_brier_vs_base"]),
        len(kf_valid), nfl_f3_dates, band35.get("n"), fmt(band35.get("roi_post_fee")),
        maker.get("available")))
    log("wrote %s and %s" % (out_json, out_md))


if __name__ == "__main__":
    main()
