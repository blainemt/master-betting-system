#!/usr/bin/env python3
"""01_NFL-03: Anytime TD (ATTD) full-season walk-forward with red-zone / inside-10 / inside-5
usage, Goal-Line Vulture Index, implied team total and opponent RZ TD rate allowed.

Research only. Zero live wiring. Live DBs read-only (file:...?mode=ro / duckdb read_only).
No bets, orders, or external sends. Outputs only inside research/freebuff_runs/.

Model (pre-registered primary):
  Stage 1: Team offensive TD expectation lambda_team ~ Poisson(exp(X_team beta)) fit on
           train team-games only (implied team total, team prior scoring/RZ rate, opponent
           prior RZ TD rate allowed / rush-vs-pass TD allowed split, home, total).
  Stage 2: Player expected TDs lambda_p = lambda_team * exp(X_player theta) with log(lambda_team)
           offset, fit by Poisson MLE on train player-weeks only (all features strictly
           week < target_week; prior seasons weighted 0.5^season_gap).
           P(>=1) = 1 - exp(-lambda_p), then Platt-calibrated on train rows only.
All evaluation default taker at the ask, exact ceil Kalshi fee ceil(0.07*P*(1-P)*100)/100.
No synthetic-ask rows; no translated_main_fair. No maker claim (shadow_sim has no KXNFLTD).
"""
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.linear_model import LogisticRegression

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import frozen_evaluator as fe  # noqa: E402

PREFIX = "nfl-03_attd_walkforward_redzone_goal_line_vulture"
OUT_JSON = os.path.join(HERE, PREFIX + ".json")
OUT_MD = os.path.join(HERE, PREFIX + ".md")
OUT_PREDS = os.path.join(HERE, "nfl-03_attd_oos_predictions.parquet")

PBP_RAW = os.path.join(ROOT, "research/nfl_specialist/ns9_cos028/raw")
PBP_2026 = "/workspace/nfl_td_1217/pbp2026.csv"
KALSHI_TD4 = "/workspace/nfl_td_1217/kalshi_td4.json"
KALSHI_TD_FILES = ["/workspace/nfl_td_1217/kalshi_td.json", "/workspace/nfl_td_1217/kalshi_td2.json",
                   "/workspace/nfl_td_1217/kalshi_td3.json", "/workspace/nfl_td_1217/kalshi_td4.json"]
MASTER_DB = os.path.join(ROOT, "data/master.db")
GAMES_CSV = os.path.join(ROOT, "data/raw/nfl_games.csv")
WEEK_TMPL = os.path.join(ROOT, "data/raw/nfl_week_{}.csv")
SNAP_TMPL = os.path.join(ROOT, "data/raw/nfl_v2/snap_counts_{}.csv")

RNG_SEED = 20261224
B_BOOT = 2000
SKILL_POS = ["QB", "RB", "WR", "TE", "FB"]
ALIAS = {"LAR": "LA", "JAC": "JAX", "WSH": "WAS", "ARZ": "ARI"}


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
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", os.path.relpath(path, ROOT)],
                           capture_output=True, text=True)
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


def american_implied(price):
    p = float(price)
    if p > 0:
        return 100.0 / (p + 100.0)
    return (-p) / (-p + 100.0)


def american_profit(price):
    p = float(price)
    if p > 0:
        return p / 100.0
    return 100.0 / (-p)


# ----------------------------------------------------------------------------------------------
# Load games & weekly stats
# ----------------------------------------------------------------------------------------------
def load_games():
    g = pd.read_csv(GAMES_CSV, low_memory=False)
    g = g[(g.season >= 2023) & (g.game_type == "REG")].copy()
    g["home_team"] = g["home_team"].map(tn)
    g["away_team"] = g["away_team"].map(tn)
    g["espn_s"] = g["espn"].astype("Int64").astype(str)
    return g


def load_weekly(games):
    rows = []
    for y in (2023, 2024, 2025, 2026):
        w = pd.read_csv(WEEK_TMPL.format(y), low_memory=False,
                        usecols=["season", "week", "season_type", "game_id", "team", "opponent_team",
                                 "player_id", "player_display_name", "position", "carries", "targets",
                                 "receptions", "rushing_tds", "receiving_tds"])
        w = w[(w.season_type == "REG") & (w.season == y)].copy()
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

    # team-week scoring totals from ALL positions (not just skill)
    team_td = w.groupby(["season", "week", "team"], as_index=False).agg(
        team_tds=("rushing_tds", "sum"), team_rush_td=("rushing_tds", "sum"),
        team_rec_td=("receiving_tds", "sum"))
    # NOTE: groupby on all positions; rushing_tds sum = team rush TD; receiving_tds sum = team rec TD

    # merge game context
    gm = games[["game_id", "season", "week", "gameday", "home_team", "away_team",
                "spread_line", "total_line"]].copy()
    w = w.merge(gm, on=["game_id"], how="left", suffixes=("", "_g"))
    # match season/week consistency
    w["home_flag"] = (w["team"] == w["home_team"]).astype(float)
    sp = pd.to_numeric(w["spread_line"], errors="coerce")
    tl = pd.to_numeric(w["total_line"], errors="coerce")
    w["team_spread"] = np.where(w["home_flag"] == 1, sp, -sp)
    w["team_implied_total"] = (tl + w["team_spread"] * 1.0) / 2.0
    w["total_line"] = tl
    w["abs_spread"] = sp.abs()
    w["game_date"] = w["gameday"]
    w["is_placeholder"] = 0
    w["market_src"] = ""
    return w, team_td


# ----------------------------------------------------------------------------------------------
# Snap counts
# ----------------------------------------------------------------------------------------------
def load_snaps(weekly):
    frames = []
    for y in (2023, 2024, 2025, 2026):
        s = pd.read_csv(SNAP_TMPL.format(y), low_memory=False,
                        usecols=["season", "week", "game_type", "player", "team", "position",
                                 "offense_pct", "offense_snaps"])
        s = s[(s.game_type == "REG") & (s.season == y)].copy()
        frames.append(s)
    s = pd.concat(frames, ignore_index=True)
    s["team"] = s["team"].map(tn)
    s["nn"] = s["player"].map(norm_name)
    s["offense_pct"] = pd.to_numeric(s["offense_pct"], errors="coerce")
    # map to gsis player_id via weekly stats (season/team/name), then global name
    name_map = weekly[["season", "team", "nn", "player_id", "position"]].drop_duplicates(
        subset=["season", "team", "nn"])
    s = s.merge(name_map[["season", "team", "nn", "player_id"]], on=["season", "team", "nn"], how="left")
    glob = mode_map(weekly, "nn", "player_id")
    miss = s["player_id"].isna()
    s.loc[miss, "player_id"] = s.loc[miss, "nn"].map(glob)
    s = s[s["player_id"].notna()].copy()
    s = s[["season", "week", "team", "player_id", "nn", "position", "offense_pct", "offense_snaps"]]
    s = s.drop_duplicates(subset=["season", "week", "team", "player_id"])
    return s


# ----------------------------------------------------------------------------------------------
# PBP aggregation (column-projected)
# ----------------------------------------------------------------------------------------------
PBP_COLS = ["season", "week", "season_type", "game_id", "posteam", "defteam", "yardline_100",
            "play_type", "rush_attempt", "pass_attempt", "qb_scramble", "qb_kneel", "qb_spike",
            "sack", "complete_pass", "touchdown", "rush_touchdown", "pass_touchdown", "td_team",
            "td_player_id", "rusher_player_id", "receiver_player_id", "goal_to_go", "drive",
            "fixed_drive"]


def load_pbp_all(pos_map):
    frames = []
    for y in (2023, 2024, 2025):
        p = pd.read_csv(os.path.join(PBP_RAW, "play_by_play_%d.csv.gz" % y), low_memory=False,
                        usecols=PBP_COLS)
        frames.append(p)
    frames.append(pd.read_csv(PBP_2026, low_memory=False, usecols=PBP_COLS))
    p = pd.concat(frames, ignore_index=True)
    p = p[(p.season_type == "REG") & p.posteam.notna()].copy()
    p["posteam"] = p["posteam"].map(tn)
    p["defteam"] = p["defteam"].map(tn)
    p["yd"] = pd.to_numeric(p["yardline_100"], errors="coerce")
    p["season"] = pd.to_numeric(p["season"], errors="coerce").astype(int)
    p["week"] = pd.to_numeric(p["week"], errors="coerce").astype(int)
    for c in ["rush_attempt", "pass_attempt", "qb_kneel", "qb_spike", "sack", "touchdown",
              "rush_touchdown", "pass_touchdown"]:
        p[c] = pd.to_numeric(p[c], errors="coerce").fillna(0).astype(int)

    # --- player-week usage ---
    car = p[(p["rush_attempt"] == 1) & (p["qb_kneel"] == 0) & p["rusher_player_id"].notna()].copy()
    car["pid"] = car["rusher_player_id"].astype(str)
    car["in20"] = (car["yd"] <= 20).astype(int)
    car["in10"] = (car["yd"] <= 10).astype(int)
    car["in5"] = (car["yd"] <= 5).astype(int)
    car["i5_td"] = ((car["rush_touchdown"] == 1) & (car["yd"] <= 5)).astype(int)
    car["rush_td"] = (car["rush_touchdown"] == 1).astype(int)
    car["pos"] = car["pid"].map(pos_map)
    car_agg = car.groupby(["season", "week", "posteam", "pid"], as_index=False).agg(
        car=("pid", "size"), rz_car=("in20", "sum"), i10_car=("in10", "sum"), i5_car=("in5", "sum"),
        rush_td=("rush_td", "sum"), i5_rush_td=("i5_td", "sum"))
    # team/qb inside-5 rush shares (team-week)
    car_team = car.groupby(["season", "week", "posteam"], as_index=False).agg(
        team_car=("pid", "size"), team_rz_car=("in20", "sum"), team_i10_car=("in10", "sum"),
        team_i5_car=("in5", "sum"), team_rush_td=("rush_td", "sum"), team_i5_rush_td=("i5_td", "sum"))
    car_qb = car[car["pos"] == "QB"].groupby(["season", "week", "posteam"], as_index=False).agg(
        team_qb_i5_car=("in5", "sum"), team_qb_i5_rush_td=("i5_td", "sum"))
    car_team = car_team.merge(car_qb, on=["season", "week", "posteam"], how="left")
    for c in ["team_qb_i5_car", "team_qb_i5_rush_td"]:
        car_team[c] = car_team[c].fillna(0)

    tgt = p[(p["pass_attempt"] == 1) & (p["sack"] == 0) & (p["qb_spike"] == 0) &
            p["receiver_player_id"].notna()].copy()
    tgt["pid"] = tgt["receiver_player_id"].astype(str)
    tgt["in20"] = (tgt["yd"] <= 20).astype(int)
    tgt["in10"] = (tgt["yd"] <= 10).astype(int)
    tgt["in5"] = (tgt["yd"] <= 5).astype(int)
    tgt["rec_td"] = (tgt["pass_touchdown"] == 1).astype(int)
    tgt_agg = tgt.groupby(["season", "week", "posteam", "pid"], as_index=False).agg(
        tgt=("pid", "size"), rz_tgt=("in20", "sum"), i10_tgt=("in10", "sum"), i5_tgt=("in5", "sum"),
        rec_td=("rec_td", "sum"))
    tgt_team = tgt.groupby(["season", "week", "posteam"], as_index=False).agg(
        team_tgt=("pid", "size"), team_rz_tgt=("in20", "sum"), team_i10_tgt=("in10", "sum"),
        team_i5_tgt=("in5", "sum"))

    player_pbp = car_agg.merge(tgt_agg, on=["season", "week", "posteam", "pid"], how="outer")
    player_pbp = player_pbp.rename(columns={"posteam": "team"})
    for c in ["car", "rz_car", "i10_car", "i5_car", "rush_td", "i5_rush_td",
              "tgt", "rz_tgt", "i10_tgt", "i5_tgt", "rec_td"]:
        player_pbp[c] = player_pbp[c].fillna(0)

    team_pbp = car_team.merge(tgt_team, on=["season", "week", "posteam"], how="outer").rename(
        columns={"posteam": "team"})
    for c in ["team_car", "team_rz_car", "team_i10_car", "team_i5_car", "team_rush_td",
              "team_i5_rush_td", "team_qb_i5_car", "team_qb_i5_rush_td",
              "team_tgt", "team_rz_tgt", "team_i10_tgt", "team_i5_tgt"]:
        team_pbp[c] = team_pbp[c].fillna(0)

    # --- drive-level RZ TD rate ---
    dkey = p["fixed_drive"].astype(str) + "|" + p["drive"].astype(str)
    p2 = p.assign(dkey=dkey)
    p2["is_rz"] = (p2["yd"] <= 20).astype(int)
    p2["off_td"] = ((p2["touchdown"] == 1) & (p2["td_team"] == p2["posteam"]) &
                    ((p2["rush_touchdown"] == 1) | (p2["pass_touchdown"] == 1))).astype(int)
    d = p2.groupby(["season", "week", "game_id", "posteam", "dkey"], as_index=False).agg(
        is_rz=("is_rz", "max"), off_td=("off_td", "max"))
    d["rz_td"] = ((d["is_rz"] == 1) & (d["off_td"] == 1)).astype(int)
    drv = d.groupby(["season", "week", "posteam"], as_index=False).agg(
        rz_drives=("is_rz", "sum"), rz_tds=("rz_td", "sum"))
    drv = drv.rename(columns={"posteam": "team"})
    team_pbp = team_pbp.merge(drv, on=["season", "week", "team"], how="left")
    team_pbp["rz_drives"] = team_pbp["rz_drives"].fillna(0)
    team_pbp["rz_tds"] = team_pbp["rz_tds"].fillna(0)
    return player_pbp, team_pbp


# ----------------------------------------------------------------------------------------------
# Market rows (Kalshi week15 real asks + Underdog 2026 real quotes)
# ----------------------------------------------------------------------------------------------
def parse_kalshi_events(ev, team_set):
    tp = ev.split("-")[-1][7:]
    for i in range(2, len(tp) - 1):
        a, b = tn(tp[:i]), tn(tp[i:])
        if a in team_set and b in team_set:
            return {a, b}
    return set()


def load_kalshi(games):
    # snapshot files: all same capture day, use td4 latest; record change counts
    snaps = {}
    for f in KALSHI_TD_FILES:
        with open(f) as fh:
            obj = json.load(fh)
        snaps[os.path.basename(f)] = {m["ticker"]: (m.get("yes_ask_dollars"), m.get("yes_bid_dollars"),
                                                     m.get("status"), m.get("result"))
                                      for m in obj["markets"] if m.get("floor_strike") == 0.5}
    changed = {k: sum(1 for t in snaps["kalshi_td4.json"] if snaps[k].get(t) != snaps["kalshi_td4.json"].get(t))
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


def load_underdog(games):
    import duckdb
    con = duckdb.connect(MASTER_DB, read_only=True)
    q = con.execute("""
        SELECT event_id, player, selection, line, price, fetched_at, pregame
        FROM quotes
        WHERE market='PROP:player_anytime_td' AND line=0.5 AND pregame=1
    """).fetchdf()
    con.close()
    q["fetched_at"] = pd.to_datetime(q["fetched_at"])
    last = q.sort_values("fetched_at").groupby(["event_id", "player", "selection"]).tail(1)
    piv = last.pivot_table(index=["event_id", "player"], columns="selection", values="price", aggfunc="last").reset_index()
    for c in ("over", "under"):
        if c not in piv.columns:
            piv[c] = np.nan
    piv = piv.rename(columns={"over": "over_price", "under": "under_price"})
    g26 = games[games.season == 2026][["game_id", "week", "gameday", "home_team", "away_team", "espn_s"]].copy()
    m = piv.merge(g26, left_on="event_id", right_on="espn_s", how="left")
    m["nn"] = m["player"].map(norm_name)
    m["teams"] = m.apply(lambda r: {r["home_team"], r["away_team"]} if pd.notna(r["home_team"]) else set(), axis=1)
    m["over_implied"] = m["over_price"].map(lambda x: american_implied(x) if pd.notna(x) else np.nan)
    m["under_implied"] = m["under_price"].map(lambda x: american_implied(x) if pd.notna(x) else np.nan)
    m["over_profit"] = m["over_price"].map(lambda x: american_profit(x) if pd.notna(x) else np.nan)
    m["under_profit"] = m["under_price"].map(lambda x: american_profit(x) if pd.notna(x) else np.nan)
    return m, len(q), len(last)


# ----------------------------------------------------------------------------------------------
# Prior accumulation helpers
# ----------------------------------------------------------------------------------------------
TEAM_VAL_COLS = ["team_tds", "rz_tds", "rz_drives", "team_i5_car", "team_qb_i5_car",
                 "team_i5_rush_td", "team_qb_i5_rush_td", "rb2_i5_car", "team_rz_car",
                 "team_rz_tgt", "team_i10_car", "team_i10_tgt", "team_car", "team_tgt",
                 "allowed_tds", "allowed_rz_tds", "allowed_rz_drives", "allowed_rush_td",
                 "allowed_rec_td"]


def compute_team_priors(tw):
    tw = tw.sort_values(["team", "season", "week"]).reset_index(drop=True)
    out = []
    for team, g in tw.groupby("team", sort=False):
        state = {}  # season -> dict sums (counts) and games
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
                p_def_td_allowed_pg=(tot["allowed_tds"] / gp) if gp > 0 else np.nan,
                p_def_rush_td_allowed_pg=(tot["allowed_rush_td"] / gp) if gp > 0 else np.nan,
                p_def_rec_td_allowed_pg=(tot["allowed_rec_td"] / gp) if gp > 0 else np.nan,
                p_def_rz_td_allowed_rate=((tot["allowed_rz_tds"] + 0.55 * 8) / (tot["allowed_rz_drives"] + 8)) if gp > 0 else np.nan,
                p_qb_i5_rush_share=((tot["team_qb_i5_car"] + 3.0 * 0.15) / (tot["team_i5_car"] + 3.0)) if gp > 0 else np.nan,
                p_qb_i5_rush_td_share=((tot["team_qb_i5_rush_td"] + 2.0 * 0.15) / (tot["team_i5_rush_td"] + 2.0)) if gp > 0 else np.nan,
                p_rb2_i5_share=((tot["rb2_i5_car"] + 2.0 * 0.10) / (tot["team_i5_car"] + 2.0)) if gp > 0 else np.nan,
                w_team_rz_car=tot["team_rz_car"], w_team_rz_tgt=tot["team_rz_tgt"],
                w_team_i10_touch=tot["team_i10_car"] + tot["team_i10_tgt"],
                w_team_i5_car=tot["team_i5_car"], w_team_touch=tot["team_car"] + tot["team_tgt"],
                w_team_tds=tot["team_tds"]))
            st = state.setdefault(S, {k: 0.0 for k in TEAM_VAL_COLS + ["games"]})
            st["games"] += 1.0
            for k in TEAM_VAL_COLS:
                st[k] += vals[k]
    res = pd.DataFrame(out).set_index("index")
    return pd.concat([tw, res], axis=1)


PLAYER_RAW_COLS = ["car", "tgt", "rz_car", "rz_tgt", "i10_car", "i10_tgt", "i5_car", "i5_tgt",
                   "rush_td", "rec_td"]


def compute_player_priors(pw):
    pw = pw.sort_values(["player_id", "season", "week", "game_id"]).reset_index(drop=True)
    res = np.zeros((len(pw), len(PLAYER_RAW_COLS) + 2), dtype=float)  # ... + wgames + snap_w
    snap_sum_arr = np.zeros(len(pw), dtype=float)
    snap_n_arr = np.zeros(len(pw), dtype=float)
    # positional index ranges per player
    pids = pw["player_id"].values
    starts = {}
    order = np.argsort(pids, kind="stable")
    # loop per player using contiguous groups after sort
    # Build index groups
    from collections import defaultdict
    groups = defaultdict(list)
    for i, pid in enumerate(pids):
        groups[pid].append(i)
    for pid, idxs in groups.items():
        state = {}
        for i in idxs:
            r = pw.iloc[i]
            S = int(r["season"])
            vals = {}
            for c in PLAYER_RAW_COLS:
                vals[c] = float(r[c]) if pd.notna(r[c]) else 0.0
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
    out = pd.DataFrame(res, columns=["w_" + c for c in PLAYER_RAW_COLS] + ["w_games", "w_snap_games"])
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
    out["snap_pct"] = np.where(out["w_snap_n"] > 0, out["w_snap_sum"] / out["w_snap_n"].replace(0, np.nan), np.nan)
    out["n_prior_games_log"] = np.log1p(out["w_games"].clip(lower=0))
    return out


# ----------------------------------------------------------------------------------------------
# Feature table construction
# ----------------------------------------------------------------------------------------------
PLAYER_FEATURES = [
    "car_pg", "tgt_pg", "touch_pg", "td_pg", "snap_pct", "rz_car_pg", "rz_tgt_pg", "i10_touch_pg",
    "i5_car_pg", "rz_carry_share", "rz_tgt_share", "rz_touch_share", "i10_touch_share",
    "gl_carry_share", "td_share_prior", "n_prior_games_log",
    "is_qb", "is_rb", "is_wr", "is_te",
    "team_implied_total", "team_spread", "total_line", "home_flag", "abs_spread",
    "off_td_pg", "off_rz_td_rate", "qb_i5_rush_share", "qb_i5_rush_td_share", "rb2_i5_share",
    "def_td_allowed_pg", "def_rush_td_allowed_pg", "def_rec_td_allowed_pg", "def_rz_td_allowed_rate",
    "is_qb_x_qb_i5_rush_share", "is_qb_x_qb_i5_td_share", "is_rb_x_rb2_i5_share",
]
VULTURE_COLS = ["qb_i5_rush_share", "qb_i5_rush_td_share", "rb2_i5_share",
                "is_qb_x_qb_i5_rush_share", "is_qb_x_qb_i5_td_share", "is_rb_x_rb2_i5_share",
                "gl_carry_share", "i5_car_pg"]
TEAM_FEATURES = ["team_implied_total", "team_spread", "total_line", "home_flag", "abs_spread",
                 "off_td_pg", "off_rz_td_rate", "def_td_allowed_pg", "def_rush_td_allowed_pg",
                 "def_rec_td_allowed_pg", "def_rz_td_allowed_rate"]


def build_features(weekly, games, snaps, pos_map):
    player_pbp, team_pbp = load_pbp_all(pos_map)

    # ---- market matched rows / placeholders ----
    kalshi, kalshi_changed, kalshi_n1 = load_kalshi(games)
    kalshi_player = kalshi[~kalshi["is_dst"]].copy()
    underdog, ud_q_rows, ud_last_rows = load_underdog(games)

    # lookup weekly stats rows by season/week/nn (with teams)
    wk_key = weekly.assign(team=weekly["team"]).set_index(["season", "week", "nn"])
    w_idx = pd.Series(range(len(weekly)), index=weekly.index)
    weekly["_row"] = np.arange(len(weekly))

    # global name->pid map from weekly stats
    glob_pid = mode_map(weekly, "nn", "player_id")

    # ---- Kalshi matching ----
    w15 = weekly[(weekly.season == 2026) & (weekly.week == 15)]
    w15_map = {}
    for _, r in w15.iterrows():
        w15_map[(r["nn"], r["team"])] = r["_row"]
    s15 = snaps[(snaps.season == 2026) & (snaps.week == 15)]
    s15_map = {}
    for _, r in s15.iterrows():
        if (r["nn"], r["team"]) not in s15_map:
            s15_map[(r["nn"], r["team"])] = r

    placeholders = []
    k_match_rows = []
    n_stats_match = n_snap_only = n_unres = 0
    for i, r in kalshi_player.iterrows():
        found = None
        for t in r["teams"]:
            j = w15_map.get((r["nn"], t))
            if j is not None:
                found = ("stats", t, j)
                break
        if found is not None:
            n_stats_match += 1
            k_match_rows.append((i, "stats", found[1], weekly.at[found[2], "player_id"],
                                 weekly.at[found[2], "position"], r["nn"], found[2]))
            continue
        snap_row = None
        for t in r["teams"]:
            if (r["nn"], t) in s15_map:
                snap_row = s15_map[(r["nn"], t)]
                break
        if snap_row is not None:
            n_snap_only += 1
            pid = glob_pid.get(r["nn"], "ext2026:" + r["nn"])
            ph_row = len(weekly) + len(placeholders)
            placeholders.append(dict(
                season=2026, week=15, season_type="REG",
                game_id=r["game_id"], team=snap_row["team"], opponent_team=None,
                player_id=pid, player_display_name=r["player"], position=snap_row["position"],
                carries=0.0, targets=0.0, receptions=0.0, rushing_tds=0.0, receiving_tds=0.0,
                nn=r["nn"], y_td=0, td_cnt=0.0,
                home_team=None, away_team=None, gameday=r["game_date"], spread_line=np.nan,
                total_line=np.nan, home_flag=np.nan, team_spread=np.nan,
                team_implied_total=np.nan, abs_spread=np.nan, game_date=r["game_date"],
                is_placeholder=1, market_src="kalshi",
                _snap_pct=snap_row["offense_pct"]))
            k_match_rows.append((i, "snap", snap_row["team"], pid, snap_row["position"], r["nn"], ph_row))
        else:
            n_unres += 1
    if placeholders:
        ph = pd.DataFrame(placeholders)
        ph["_snap_pct"] = ph["_snap_pct"]
        weekly = pd.concat([weekly, ph.drop(columns=["_snap_pct"])], ignore_index=True)
        weekly["_row"] = np.arange(len(weekly))
        # add snapshot pct into snaps? easier: stash via separate snap map later
        extra_snap = ph[["season", "week", "team", "player_id", "nn", "position", "_snap_pct"]].rename(
            columns={"_snap_pct": "offense_pct"})
        extra_snap["offense_snaps"] = np.nan
        snaps = pd.concat([snaps, extra_snap[snaps.columns]], ignore_index=True)

    # map team->opponent/game context for placeholders
    games_by_gid = games.set_index("game_id")[["home_team", "away_team", "spread_line", "total_line", "gameday"]]
    for idx in weekly.index[weekly["is_placeholder"] == 1]:
        gid = weekly.at[idx, "game_id"]
        if gid in games_by_gid.index:
            gr = games_by_gid.loc[gid]
            if isinstance(gr, pd.DataFrame):
                gr = gr.iloc[0]
            weekly.at[idx, "home_team"] = gr["home_team"]
            weekly.at[idx, "away_team"] = gr["away_team"]
            weekly.at[idx, "spread_line"] = gr["spread_line"]
            weekly.at[idx, "total_line"] = gr["total_line"]
            weekly.at[idx, "gameday"] = gr["gameday"]
            t = weekly.at[idx, "team"]
            weekly.at[idx, "opponent_team"] = gr["away_team"] if t == gr["home_team"] else gr["home_team"]
            hf = 1.0 if t == gr["home_team"] else 0.0
            weekly.at[idx, "home_flag"] = hf
            sp = gr["spread_line"]
            weekly.at[idx, "team_spread"] = sp if hf == 1 else -sp
            weekly.at[idx, "total_line"] = gr["total_line"]
            weekly.at[idx, "team_implied_total"] = (gr["total_line"] + weekly.at[idx, "team_spread"]) / 2.0
            weekly.at[idx, "abs_spread"] = abs(sp) if pd.notna(sp) else np.nan
            weekly.at[idx, "game_date"] = gr["gameday"]

    # ---- Underdog matching (weeks 7-15, outcomes known) ----
    ud_rows = []
    ud_stats = ud_snap = ud_unres = 0
    wk_by = {}
    for _, r in weekly[(weekly.season == 2026) & (weekly.week >= 7) & (weekly.week <= 15)].iterrows():
        wk_by.setdefault((r["week"], r["nn"], r["team"]), r["_row"])
    ph_by = {}
    for _, r in weekly[weekly["is_placeholder"] == 1].iterrows():
        ph_by.setdefault((int(r["week"]), r["nn"], r["team"]), r["_row"])
    snap_by = {}
    for _, r in snaps[(snaps.season == 2026) & (snaps.week >= 7) & (snaps.week <= 15)].iterrows():
        snap_by.setdefault((r["week"], r["nn"], r["team"]), r)
    ud_valid_weeks = set(range(7, 16))
    for i, r in underdog.iterrows():
        if pd.isna(r["week"]) or int(r["week"]) not in ud_valid_weeks:
            continue
        ww = int(r["week"])
        found = None
        for t in r["teams"]:
            j = wk_by.get((ww, r["nn"], t))
            if j is not None:
                found = ("stats", t, j)
                break
        if found is not None:
            ud_stats += 1
            ud_rows.append(dict(ud_i=i, kind="stats", week=ww, team=found[1],
                                player_id=weekly.at[found[2], "player_id"],
                                position=weekly.at[found[2], "position"], nn=r["nn"], row=found[2]))
            continue
        existing = None
        for t in r["teams"]:
            if (ww, r["nn"], t) in ph_by:
                existing = (t, ph_by[(ww, r["nn"], t)])
                break
        if existing is not None:
            ud_snap += 1
            rid = existing[1]
            ud_rows.append(dict(ud_i=i, kind="snap", week=ww, team=existing[0],
                                player_id=weekly.at[rid, "player_id"],
                                position=weekly.at[rid, "position"], nn=r["nn"], row=rid))
            continue
        srow = None
        for t in r["teams"]:
            if (ww, r["nn"], t) in snap_by:
                srow = snap_by[(ww, r["nn"], t)]
                break
        if srow is not None:
            ud_snap += 1
            pid = glob_pid.get(r["nn"], "ext2026:" + r["nn"])
            gid = r["game_id"]
            ph_row = len(weekly)
            weekly.loc[ph_row] = dict(
                season=2026, week=ww, season_type="REG", game_id=gid, team=srow["team"],
                opponent_team=None, player_id=pid, player_display_name=r["player"],
                position=srow["position"], carries=0.0, targets=0.0, receptions=0.0,
                rushing_tds=0.0, receiving_tds=0.0, nn=r["nn"], y_td=0, td_cnt=0.0,
                home_team=None, away_team=None, gameday=None, spread_line=np.nan, total_line=np.nan,
                home_flag=np.nan, team_spread=np.nan, team_implied_total=np.nan, abs_spread=np.nan,
                game_date=None, is_placeholder=1, market_src="underdog")
            ext = pd.DataFrame([dict(season=2026, week=ww, team=srow["team"], player_id=pid,
                                     nn=r["nn"], position=srow["position"],
                                     offense_pct=srow["offense_pct"], offense_snaps=np.nan)])
            snaps = pd.concat([snaps, ext[snaps.columns]], ignore_index=True)
            # fill game context
            if gid in games_by_gid.index:
                gr = games_by_gid.loc[gid]
                if isinstance(gr, pd.DataFrame):
                    gr = gr.iloc[0]
                t = srow["team"]
                hf = 1.0 if t == gr["home_team"] else 0.0
                sp = gr["spread_line"]
                weekly.at[ph_row, "home_team"] = gr["home_team"]
                weekly.at[ph_row, "away_team"] = gr["away_team"]
                weekly.at[ph_row, "spread_line"] = sp
                weekly.at[ph_row, "total_line"] = gr["total_line"]
                weekly.at[ph_row, "gameday"] = gr["gameday"]
                weekly.at[ph_row, "game_date"] = gr["gameday"]
                weekly.at[ph_row, "opponent_team"] = gr["away_team"] if t == gr["home_team"] else gr["home_team"]
                weekly.at[ph_row, "home_flag"] = hf
                weekly.at[ph_row, "team_spread"] = sp if hf == 1 else -sp
                weekly.at[ph_row, "team_implied_total"] = (gr["total_line"] + weekly.at[ph_row, "team_spread"]) / 2.0
                weekly.at[ph_row, "abs_spread"] = abs(sp) if pd.notna(sp) else np.nan
            ph_by[(ww, r["nn"], srow["team"])] = ph_row
            ud_rows.append(dict(ud_i=i, kind="snap", week=ww, team=srow["team"], player_id=pid,
                                position=srow["position"], nn=r["nn"], row=ph_row))
        else:
            ud_unres += 1
    ud_match = pd.DataFrame(ud_rows)

    # ---- skill table ----
    weekly["_row"] = np.arange(len(weekly))
    skill = weekly[weekly["position"].isin(SKILL_POS)].copy().reset_index(drop=True)
    skill["_row"] = np.arange(len(skill))
    # keep original weekly index mapping for kalshi/ud match rows
    # Rebuild a lookup from original weekly row order? simpler: use merge keys on season/week/team/pid/nn
    # attach offense_pct current (used only as history for later weeks)
    sn = snaps.drop_duplicates(subset=["season", "week", "team", "player_id"])
    skill = skill.merge(sn[["season", "week", "team", "player_id", "offense_pct"]],
                        on=["season", "week", "team", "player_id"], how="left")
    for c in ["car", "rz_car", "i10_car", "i5_car", "rush_td", "i5_rush_td",
              "tgt", "rz_tgt", "i10_tgt", "i5_tgt", "rec_td"]:
        if c not in skill.columns:
            skill[c] = 0.0
        skill[c] = pd.to_numeric(skill[c], errors="coerce").fillna(0.0)
    # merge position map for PBP used above? (pos_map used inside load_pbp_all)
    # team-week table
    tw_rows = []
    for _, r in games.iterrows():
        for side, t, o in (("home", r["home_team"], r["away_team"]),
                           ("away", r["away_team"], r["home_team"])):
            hf = 1.0 if side == "home" else 0.0
            spv = pd.to_numeric(pd.Series([r["spread_line"]]), errors="coerce").iloc[0]
            tlv = pd.to_numeric(pd.Series([r["total_line"]]), errors="coerce").iloc[0]
            tspread = spv if hf == 1 else -spv
            tw_rows.append(dict(season=int(r["season"]), week=int(r["week"]), game_id=r["game_id"],
                                team=t, opp=o, home_flag=hf, team_spread=tspread, total_line=tlv,
                                team_implied_total=(tlv + tspread) / 2.0 if pd.notna(tlv) and pd.notna(tspread) else np.nan,
                                abs_spread=abs(spv) if pd.notna(spv) else np.nan, game_date=r["gameday"]))
    tw = pd.DataFrame(tw_rows)
    # team scoring totals from ALL rows of weekly stats (team_td computed before skill filter -> recompute)
    team_td_all = weekly.groupby(["season", "week", "team"], as_index=False).agg(
        team_tds=("rushing_tds", "sum"), team_rush_td=("rushing_tds", "sum"),
        team_rec_td=("receiving_tds", "sum"))
    tw = tw.merge(team_td_all, on=["season", "week", "team"], how="left")
    tw = tw.merge(team_pbp, on=["season", "week", "team"], how="left")
    # rb2 i5 carry share (within-week RB2 by carries) from skill rows with PBP i5_car
    sk_rb = skill[skill["position"] == "RB"][["season", "week", "team", "player_id", "nn",
                                              "player_display_name", "carries", "i5_car"]].copy()
    sk_rb = sk_rb.sort_values(["season", "week", "team", "carries"], ascending=[True, True, True, False])
    sk_rb["rb_rank"] = sk_rb.groupby(["season", "week", "team"]).cumcount() + 1
    rb2 = sk_rb[sk_rb["rb_rank"] == 2].groupby(["season", "week", "team"], as_index=False).agg(
        rb2_i5_car=("i5_car", "sum"))
    tw = tw.merge(rb2, on=["season", "week", "team"], how="left")
    # fill counts
    fill_cols = ["team_tds", "team_rush_td", "team_rec_td", "team_car", "team_rz_car",
                 "team_i10_car", "team_i5_car", "team_rush_td_pbp", "team_i5_rush_td",
                 "team_qb_i5_car", "team_qb_i5_rush_td", "team_tgt", "team_rz_tgt", "team_i10_tgt",
                 "team_i5_tgt", "rz_drives", "rz_tds", "rb2_i5_car"]
    for c in fill_cols:
        if c not in tw.columns:
            tw[c] = 0.0
        tw[c] = pd.to_numeric(tw[c], errors="coerce").fillna(0.0)
    # allowed stats: opponent's team-week values
    tw_opp = tw[["season", "week", "game_id", "team", "team_tds", "team_rush_td", "team_rec_td",
                 "rz_drives", "rz_tds"]].rename(columns={
        "team": "opp", "team_tds": "allowed_tds", "team_rush_td": "allowed_rush_td",
        "team_rec_td": "allowed_rec_td", "rz_drives": "allowed_rz_drives", "rz_tds": "allowed_rz_tds"})
    tw = tw.merge(tw_opp, on=["season", "week", "game_id", "opp"], how="left")
    for c in ["allowed_tds", "allowed_rush_td", "allowed_rec_td", "allowed_rz_drives", "allowed_rz_tds"]:
        tw[c] = pd.to_numeric(tw[c], errors="coerce").fillna(0.0)
    # team prior features
    twp = compute_team_priors(tw)  # retains sorted tw columns aligned with prior columns
    # player prior raw sums
    skill["_pid_key"] = skill["player_id"]
    # merge player_pbp by player_id
    pp = player_pbp.rename(columns={"pid": "player_id"})
    cols_pp = [c for c in pp.columns if c != "team"]
    skill = skill.drop(columns=[c for c in cols_pp if c in skill.columns and c not in
                                ["season", "week", "player_id"]], errors="ignore")
    # careful: drop only PBP count columns we will re-merge
    pbp_cnt = ["car", "rz_car", "i10_car", "i5_car", "rush_td", "i5_rush_td",
               "tgt", "rz_tgt", "i10_tgt", "i5_tgt", "rec_td"]
    skill = skill.drop(columns=[c for c in pbp_cnt if c in skill.columns], errors="ignore")
    skill = skill.merge(pp[["season", "week", "team", "player_id"] + pbp_cnt],
                        on=["season", "week", "team", "player_id"], how="left")
    for c in pbp_cnt:
        skill[c] = pd.to_numeric(skill[c], errors="coerce").fillna(0.0)
    # player prior features
    pw = compute_player_priors(skill)
    pw = pw.merge(twp[["season", "week", "team", "w_team_rz_car", "w_team_rz_tgt",
                       "w_team_i10_touch", "w_team_i5_car", "w_team_touch", "w_team_tds",
                       "p_off_td_pg", "p_off_rz_td_rate", "p_qb_i5_rush_share",
                       "p_qb_i5_rush_td_share", "p_rb2_i5_share"]],
                  on=["season", "week", "team"], how="left")
    # opponent defensive prior features
    opp_prior = twp[["season", "week", "team", "p_def_td_allowed_pg", "p_def_rush_td_allowed_pg",
                     "p_def_rec_td_allowed_pg", "p_def_rz_td_allowed_rate"]].rename(
        columns={"team": "opponent_team", "p_def_td_allowed_pg": "def_td_allowed_pg",
                 "p_def_rush_td_allowed_pg": "def_rush_td_allowed_pg",
                 "p_def_rec_td_allowed_pg": "def_rec_td_allowed_pg",
                 "p_def_rz_td_allowed_rate": "def_rz_td_allowed_rate"})
    pw = pw.merge(opp_prior, on=["season", "week", "opponent_team"], how="left")

    # shares with smoothing
    pw["rz_carry_share"] = pw["w_rz_car"] / (pw["w_team_rz_car"].fillna(0) + 5.0)
    pw["rz_tgt_share"] = pw["w_rz_tgt"] / (pw["w_team_rz_tgt"].fillna(0) + 5.0)
    pw["rz_touch_share"] = (pw["w_rz_car"] + pw["w_rz_tgt"]) / (
        pw["w_team_rz_car"].fillna(0) + pw["w_team_rz_tgt"].fillna(0) + 5.0)
    pw["i10_touch_share"] = (pw["w_i10_car"] + pw["w_i10_tgt"]) / (pw["w_team_i10_touch"].fillna(0) + 5.0)
    pw["gl_carry_share"] = pw["w_i5_car"] / (pw["w_team_i5_car"].fillna(0) + 3.0)
    pw["td_share_prior"] = (pw["w_rush_td"] + pw["w_rec_td"]) / (pw["w_team_tds"].fillna(0) + 2.0)
    pw["off_td_pg"] = pw["p_off_td_pg"]
    pw["off_rz_td_rate"] = pw["p_off_rz_td_rate"]
    pw["qb_i5_rush_share"] = pw["p_qb_i5_rush_share"]
    pw["qb_i5_rush_td_share"] = pw["p_qb_i5_rush_td_share"]
    pw["rb2_i5_share"] = pw["p_rb2_i5_share"]
    pw["is_qb"] = (pw["position"] == "QB").astype(float)
    pw["is_rb"] = pw["position"].isin(["RB", "FB"]).astype(float)
    pw["is_wr"] = (pw["position"] == "WR").astype(float)
    pw["is_te"] = (pw["position"] == "TE").astype(float)
    pw["is_qb_x_qb_i5_rush_share"] = pw["is_qb"] * pw["qb_i5_rush_share"].fillna(0)
    pw["is_qb_x_qb_i5_td_share"] = pw["is_qb"] * pw["qb_i5_rush_td_share"].fillna(0)
    pw["is_rb_x_rb2_i5_share"] = pw["is_rb"] * pw["rb2_i5_share"].fillna(0)

    # team model table
    tw_model = twp.copy()
    tw_model["off_td_pg"] = tw_model["p_off_td_pg"]
    tw_model["off_rz_td_rate"] = tw_model["p_off_rz_td_rate"]
    # opponent defensive prior features for team model rows
    tw_model = tw_model.merge(opp_prior, left_on=["season", "week", "opp"],
                              right_on=["season", "week", "opponent_team"],
                              how="left", suffixes=("", "_opp"))
    tw_model["home_flag"] = tw_model["home_flag"].fillna(0)
    return pw, tw_model, kalshi_player, ud_match, underdog, snap_stats_dict(
        kalshi_n1=kalshi_n1, kalshi_changed=kalshi_changed, n_stats_match=n_stats_match,
        n_snap_only=n_snap_only, n_unres=n_unres, ud_stats=ud_stats, ud_snap=ud_snap,
        ud_unres=ud_unres, ud_q_rows=ud_q_rows, ud_last_rows=ud_last_rows)


def snap_stats_dict(**kw):
    return kw


# ----------------------------------------------------------------------------------------------
# Poisson GLM with offset & L2
# ----------------------------------------------------------------------------------------------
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
    # team stage
    ttr = tw_model[train_mask_team].copy()
    ttr = ttr[ttr["team_tds"].notna()]
    Xt, med_t, sc_t = prep_matrix(ttr, TEAM_FEATURES)
    yt = pd.to_numeric(ttr["team_tds"], errors="coerce").fillna(0).values
    w_team = fit_poisson_glm(Xt, yt, offset=np.zeros(len(ttr)), l2=l2_team)
    # predict team lambda for ALL team rows
    Xt_all, _, _ = prep_matrix(tw_model, TEAM_FEATURES, med_t, sc_t)
    eta_t = np.clip(w_team[0] + Xt_all @ w_team[1:], -6, 6)
    tw_model = tw_model.copy()
    tw_model["lambda_team"] = np.exp(eta_t)

    # player stage
    ptr = pw[train_mask_player].copy()
    ptr = ptr[ptr["w_games"] > 0.05]
    ptr = ptr.merge(tw_model[["season", "week", "game_id", "team", "lambda_team"]],
                    on=["season", "week", "game_id", "team"], how="left")
    ptr["lambda_team"] = ptr["lambda_team"].fillna(1.3)
    Xp, med_p, sc_p = prep_matrix(ptr, feat_cols)
    yp = pd.to_numeric(ptr["td_cnt"], errors="coerce").fillna(0).values
    off = np.log(np.clip(ptr["lambda_team"].values, 0.05, 10.0))
    w_pl = fit_poisson_glm(Xp, yp, offset=off, l2=l2_player)

    # raw train probabilities + Platt calibration
    eta = np.clip(w_pl[0] + Xp @ w_pl[1:] + off, -12, 12)
    lam_p = np.exp(eta)
    p_raw_train = 1.0 - np.exp(-lam_p)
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
    lam_p = np.exp(eta)
    p_raw = 1.0 - np.exp(-lam_p)
    a, b = model["platt"]
    p = sigmoid(a * logit(p_raw) + b)
    out["p_raw"] = p_raw
    out["p_model"] = p
    return out


# ----------------------------------------------------------------------------------------------
# Metrics & cluster bootstrap
# ----------------------------------------------------------------------------------------------
def brier(p, y):
    p = np.asarray(p, float); y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece_10(p, y):
    p = np.asarray(p, float); y = np.asarray(y, float)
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


def cluster_boot_ratio(clusters, num, den, B=B_BOOT, seed=RNG_SEED):
    """Cluster-resample sum(num)/sum(den). Returns (lo, hi, p_le0, boot_mean)."""
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    cnum = np.bincount(codes, weights=np.asarray(num, float), minlength=C)
    cden = np.bincount(codes, weights=np.asarray(den, float), minlength=C)
    rng = np.random.default_rng(seed)
    mat = rng.integers(0, C, size=(B, C))
    sn = cnum[mat].sum(axis=1)
    sd = cden[mat].sum(axis=1)
    ok = sd > 0
    stats = sn[ok] / sd[ok]
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_le0 = (np.sum(stats <= 0) + 1) / (len(stats) + 1)
    return float(lo), float(hi), float(p_le0), float(np.mean(stats))


def cluster_boot_delta(clusters, val, B=B_BOOT, seed=RNG_SEED):
    """Cluster bootstrap of mean(val) (val = per-row metric difference, positive = better)."""
    return cluster_boot_ratio(clusters, val, np.ones(len(val)), B=B, seed=seed)


def cluster_boot_ece(clusters, p, y, B=B_BOOT, seed=RNG_SEED, threshold=0.03):
    p = np.asarray(p, float); y = np.asarray(y, float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    edges = np.linspace(0, 1, 11)
    bidx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, 9)
    cnt = np.zeros((C, 10)); sp_ = np.zeros((C, 10)); sy = np.zeros((C, 10))
    for c in range(C):
        m = codes == c
        cnt[c] = np.bincount(bidx[m], minlength=10)
        sp_[c] = np.bincount(bidx[m], weights=p[m], minlength=10)
        sy[c] = np.bincount(bidx[m], weights=y[m], minlength=10)
    rng = np.random.default_rng(seed)
    mat = rng.integers(0, C, size=(B, C))
    bc = mat @ cnt; bp = mat @ sp_; by = mat @ sy
    n = bc.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        e = np.nansum(np.where(bc > 0, (bc / n[:, None]) * np.abs(by / np.where(bc > 0, bc, 1) - bp / np.where(bc > 0, bc, 1)), 0.0), axis=1)
    e = e[np.isfinite(e)]
    p_gt_thr = (np.sum(e > threshold) + 1) / (len(e) + 1)
    lo, hi = np.percentile(e, [2.5, 97.5])
    return float(lo), float(hi), float(p_gt_thr), float(np.mean(e))


def fold_metrics(df, p_col, y_col="y_td", p_base=None, clusters_col="game_id", seed=RNG_SEED):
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


def market_metrics(df, p_model_col, p_market_col, y_col="y_td", clusters_col="game_id", seed=RNG_SEED):
    y = df[y_col].values.astype(float)
    pm = df[p_model_col].values.astype(float)
    pk = df[p_market_col].values.astype(float)
    n = len(df)
    out = dict(n=int(n), n_games=int(df[clusters_col].nunique()), hit_rate=float(y.mean()),
               brier_model=float(brier(pm, y)), brier_market=float(brier(pk, y)),
               log_loss_model=float(logloss(pm, y)), log_loss_market=float(logloss(pk, y)),
               ece_model=float(ece_10(pm, y)), brier_skill_vs_market=float(1 - brier(pm, y) / brier(pk, y)) if brier(pk, y) > 0 else None)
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


def bh_holm(cells):
    """cells: list of dicts with cell_id, p_value. Adds q_bh, p_holm."""
    m = len(cells)
    ps = np.array([c["p_value"] if c["p_value"] is not None else 1.0 for c in cells], float)
    order = np.argsort(ps)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        q[i] = min(prev, ps[i] * m / (rank + 1))
        prev = q[i]
    holm = np.empty(m)
    for rank, i in enumerate(order):
        holm[i] = min(1.0, max(0.0, ps[i] * (m - rank)))
    # enforce monotone holm
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, holm[i])
        holm[i] = min(1.0, run)
    for i, c in enumerate(cells):
        c["q_bh"] = float(q[i])
        c["p_holm"] = float(holm[i])
    return cells


# ----------------------------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------------------------
def main():
    t0 = time.time()
    print("[nfl-03] loading data...", flush=True)
    games = load_games()
    weekly, team_td = load_weekly(games)
    snaps = load_snaps(weekly)
    pos_map = mode_map(weekly, "player_id", "position")

    pw, tw_model, kalshi_player, ud_match, underdog, stats = build_features(weekly, games, snaps, pos_map)
    print("[nfl-03] features built rows=%d kalshi_stats=%d kalshi_snap=%d kalshi_unres=%d ud_stats=%d ud_snap=%d ud_unres=%d (%.1fs)" % (
        len(pw), stats["n_stats_match"], stats["n_snap_only"], stats["n_unres"], stats["ud_stats"],
        stats["ud_snap"], stats["ud_unres"], time.time() - t0), flush=True)

    # map kalshi matched rows to feature table via keys (season,week,team,nn,player_id)
    # Reconstruct kalshi match info from game/team/nn/player via merge
    kp = kalshi_player.copy()
    kp["season"] = 2026; kp["week"] = 15
    # attach matched team/pid from feature table keyed by nn and team in teams
    fw15 = pw[(pw.season == 2026) & (pw.week == 15) & (pw.is_placeholder.isin([0, 1]))].copy()
    # feature rows include skill only; Kalshi D/ST excluded already
    key_w15 = {}
    for _, r in fw15.iterrows():
        key_w15.setdefault((r["nn"], r["team"]), r.name)
    k_match = []
    for i, r in kp.iterrows():
        rn = None
        for t in r["teams"]:
            j = key_w15.get((r["nn"], t))
            if j is not None:
                rn = j; tm = t; break
        if rn is not None:
            k_match.append((i, tm, rn))
    km = pd.DataFrame(k_match, columns=["ki", "team", "frow"])
    print("[nfl-03] kalshi mapped to features:", len(km), "of", len(kp), flush=True)

    # pre-registered feature definitions
    F1_tr_s = {2023}
    F2_tr_s = {2023, 2024}

    def mask_player_seasons(pw, seasons):
        return pw["season"].isin(seasons)

    def mask_team_seasons(tw, seasons):
        return tw["season"].isin(seasons)

    def mask_player_upto(train_seasons, cutoff2026):
        return (pw["season"].isin(train_seasons)) | ((pw["season"] == 2026) & (pw["week"] < cutoff2026))

    def mask_team_upto(train_seasons, cutoff2026):
        return (tw_model["season"].isin(train_seasons)) | ((tw_model["season"] == 2026) & (tw_model["week"] < cutoff2026))

    # ---------- F1: train 2023 -> test 2024 ----------
    print("[nfl-03] fit F1...", flush=True)
    m_f1 = fit_model(pw, tw_model, mask_player_seasons(pw, F1_tr_s), mask_team_seasons(tw_model, F1_tr_s), PLAYER_FEATURES)
    test_f1 = pw[(pw.season == 2024) & (pw.is_placeholder == 0) & (pw["w_games"] > 0)].copy()
    pred_f1 = predict_model(m_f1, test_f1)
    train_f1_base_rows = pw[mask_player_seasons(pw, F1_tr_s) & (pw["w_games"] > 0) & (pw.is_placeholder == 0)]
    base_f1 = float(train_f1_base_rows["y_td"].mean())
    res_f1 = fold_metrics(pred_f1, "p_model", "y_td", p_base=base_f1)

    # ---------- F2: train 2023-2024 -> test 2025 ----------
    print("[nfl-03] fit F2...", flush=True)
    m_f2 = fit_model(pw, tw_model, mask_player_seasons(pw, F2_tr_s), mask_team_seasons(tw_model, F2_tr_s), PLAYER_FEATURES)
    test_f2 = pw[(pw.season == 2025) & (pw.is_placeholder == 0) & (pw["w_games"] > 0)].copy()
    pred_f2 = predict_model(m_f2, test_f2)
    train_f2_base_rows = pw[mask_player_seasons(pw, F2_tr_s) & (pw["w_games"] > 0) & (pw.is_placeholder == 0)]
    base_f2 = float(train_f2_base_rows["y_td"].mean())
    res_f2 = fold_metrics(pred_f2, "p_model", "y_td", p_base=base_f2)

    # band consistency proxy on F1/F2 (no real ATTD prices exist there)
    band_stats = {}
    for nm, dfp in (("F1", pred_f1), ("F2", pred_f2)):
        b = dfp[(dfp["p_model"] >= 0.35) & (dfp["p_model"] <= 0.65)]
        if len(b):
            edge = b["y_td"].values.astype(float) - b["p_model"].values.astype(float)
            lo, hi, pv, bm = cluster_boot_delta(b["game_id"].values, edge, seed=RNG_SEED)
            band_stats[nm] = dict(n=int(len(b)), hit_rate=float(b["y_td"].mean()),
                                  mean_p_model=float(b["p_model"].mean()),
                                  edge=float(np.mean(edge)), edge_ci95=[lo, hi],
                                  p_edge_le0=pv, n_games=int(b["game_id"].nunique()))
        else:
            band_stats[nm] = dict(n=0, edge=None, edge_ci95=[None, None], p_edge_le0=None)

    # ---------- F3: train 2023-2025 + 2026 wk1-14 -> test 2026 week15 Kalshi ----------
    print("[nfl-03] fit F3...", flush=True)
    m_f3 = fit_model(pw, tw_model,
                     mask_player_upto({2023, 2024, 2025}, 15),
                     mask_team_upto({2023, 2024, 2025}, 15), PLAYER_FEATURES)
    f3_rows = pw[(pw.season == 2026) & (pw.week == 15)].copy()
    pred_f3_all = predict_model(m_f3, f3_rows)
    # join kalshi market rows
    f3_join = pred_f3_all.reset_index(drop=True)
    f3_join["_fidx"] = np.arange(len(f3_join))
    f3_map = {}
    for _, r in f3_join.iterrows():
        f3_map.setdefault((r["nn"], r["team"]), r["_fidx"])
    krows = []
    n_unres_k = 0
    n_non_skill = 0
    w15_all = weekly[(weekly.season == 2026) & (weekly.week == 15)]
    w15_non_skill = set(zip(w15_all.loc[~w15_all["position"].isin(SKILL_POS), "nn"],
                            w15_all.loc[~w15_all["position"].isin(SKILL_POS), "team"]))
    for i, r in kalshi_player.iterrows():
        j = None; tm = None
        for t in r["teams"]:
            if (r["nn"], t) in f3_map:
                j = f3_map[(r["nn"], t)]; tm = t; break
        if j is None:
            if any((r["nn"], t) in w15_non_skill for t in r["teams"]):
                n_non_skill += 1
            else:
                n_unres_k += 1
            continue
        fr = f3_join.iloc[j]
        krows.append(dict(ticker=r["ticker"], event=r["event"], player=r["player"],
                          team=tm, opponent=fr["opponent_team"], position=fr["position"],
                          game_id=r["game_id"] if pd.notna(r["game_id"]) else fr["game_id"],
                          game_date=r["game_date"] if pd.notna(r["game_date"]) else fr["game_date"],
                          yes_bid=r["yes_bid"], yes_ask=r["yes_ask"],
                          no_bid=r["no_bid"], no_ask=r["no_ask"],
                          spread=r["yes_ask"] - r["yes_bid"],
                          p_model=float(fr["p_model"]), p_raw=float(fr["p_raw"]),
                          y=int(fr["y_td"]), matched_kind=("stats" if fr["is_placeholder"] == 0 else "snap_only"),
                          rules_primary=r["rules_primary"]))
    kf = pd.DataFrame(krows)
    kf["p_mid"] = (kf["yes_bid"] + kf["yes_ask"]) / 2.0
    # fees per contract
    kf["fee_yes"] = kalshi_taker_fee(kf["yes_ask"].values)
    kf["fee_no"] = kalshi_taker_fee(kf["no_ask"].values)
    kf["spread_ok"] = (kf["spread"] <= 0.050001)
    kf_valid = kf[kf["spread_ok"]].copy()
    base_f3 = float(pw[(mask_player_upto({2023, 2024, 2025}, 15)) & (pw["w_games"] > 0) & (pw.is_placeholder == 0)]["y_td"].mean())

    f3_mk = market_metrics(kf_valid, "p_model", "p_mid", "y", clusters_col="game_id")
    f3_mk["base_rate"] = base_f3
    f3_mk["brier_base"] = float(brier(np.full(len(kf_valid), base_f3), kf_valid["y"].values))
    f3_mk["delta_brier_vs_base"] = f3_mk["brier_base"] - f3_mk["brier_model"]
    val_b3 = (kf_valid["y"].values - base_f3) ** 2 - (kf_valid["y"].values - kf_valid["p_model"].values) ** 2
    lo, hi, pv, bm = cluster_boot_delta(kf_valid["game_id"].values, val_b3, seed=RNG_SEED)
    f3_mk["delta_brier_vs_base_ci95"] = [lo, hi]
    f3_mk["p_delta_brier_vs_base_le0"] = pv
    f3_mk["log_loss_base"] = float(logloss(np.full(len(kf_valid), base_f3), kf_valid["y"].values))
    f3_mk["brier_market_ask"] = float(brier(kf_valid["yes_ask"].values, kf_valid["y"].values))
    f3_mk["log_loss_market_ask"] = float(logloss(kf_valid["yes_ask"].values, kf_valid["y"].values))
    # ECE bootstrap
    elo, ehi, ep, em = cluster_boot_ece(kf_valid["game_id"].values, kf_valid["p_model"].values,
                                        kf_valid["y"].values, seed=RNG_SEED)
    f3_mk["ece_10bin_ci95"] = [elo, ehi]
    f3_mk["p_ece_gt_0.03"] = ep

    # YES hidden lock subset: all player 1+ in band 0.35<=yes_ask<=0.65, spread<=0.05
    kf_band = kf_valid[(kf_valid["yes_ask"] >= 0.35) & (kf_valid["yes_ask"] <= 0.65)].copy()
    band_f3 = {}
    if len(kf_band):
        edge = kf_band["y"].values.astype(float) - (kf_band["yes_ask"].values + kf_band["fee_yes"].values)
        lo, hi, pv, bm = cluster_boot_delta(kf_band["game_id"].values, edge, seed=RNG_SEED)
        fee_col = fe.evaluate(kf_band.assign(outcome=kf_band["y"], p_market=kf_band["yes_ask"],
                                             p_model=kf_band["p_model"], gid=kf_band["game_id"],
                                             date=kf_band["game_date"]),
                              colmap={"outcome": "outcome", "p_market": "p_market", "p_model": "p_model",
                                      "group": "gid", "date": "date"},
                              liquidity="taker", fee_series="standard", stake="dollar", B=B_BOOT,
                              cluster_col="gid")
        band_f3 = dict(n=int(len(kf_band)), hit_rate=float(kf_band["y"].mean()),
                       mean_yes_ask=float(kf_band["yes_ask"].mean()),
                       mean_ask_plus_fee=float((kf_band["yes_ask"] + kf_band["fee_yes"]).mean()),
                       edge_hit_minus_cost=float(np.mean(edge)),
                       edge_ci95=[lo, hi], p_edge_le0=pv,
                       n_games=int(kf_band["game_id"].nunique()),
                       roi_post_fee=fee_col.get("roi_post_fee"),
                       roi_post_fee_ci95_cluster=fee_col.get("roi_post_fee_boot95_cluster"),
                       p_roi_le0=fee_col.get("p_value_roi_post_fee_le0"),
                       n_priced=fee_col.get("n_priced"))
    else:
        band_f3 = dict(n=0, edge=None, edge_ci95=[None, None], p_edge_le0=None)
    # model-selected subset in band (secondary)
    kf_ms = kf_band[kf_band["p_model"] >= kf_band["yes_ask"] + kf_band["fee_yes"]]
    model_sel_f3 = dict(n=int(len(kf_ms)))
    if len(kf_ms) >= 10:
        edge_ms = kf_ms["y"].values.astype(float) - (kf_ms["yes_ask"].values + kf_ms["fee_yes"].values)
        lo, hi, pv, bm = cluster_boot_delta(kf_ms["game_id"].values, edge_ms, seed=RNG_SEED)
        model_sel_f3.update(hit_rate=float(kf_ms["y"].mean()),
                            mean_ask_plus_fee=float((kf_ms["yes_ask"] + kf_ms["fee_yes"]).mean()),
                            edge=float(np.mean(edge_ms)), edge_ci95=[lo, hi], p_edge_le0=pv)

    # YES all resolvable (non-band) ROI
    all_yes_eval = fe.evaluate(kf_valid.assign(outcome=kf_valid["y"], p_market=kf_valid["yes_ask"],
                                               p_model=kf_valid["p_model"], gid=kf_valid["game_id"],
                                               date=kf_valid["game_date"]),
                               colmap={"outcome": "outcome", "p_market": "p_market", "p_model": "p_model",
                                       "group": "gid", "date": "date"},
                               liquidity="taker", fee_series="standard", stake="dollar", B=B_BOOT,
                               cluster_col="gid")

    # NO ceiling: no_ask >= 0.80, spread<=0.05
    no_sub = kf_valid[kf_valid["no_ask"] >= 0.80].copy()
    no_ceiling = dict(n=int(len(no_sub)))
    if len(no_sub):
        no_eval = fe.evaluate(no_sub.assign(outcome=1 - no_sub["y"], p_market=no_sub["no_ask"],
                                            gid=no_sub["game_id"], date=no_sub["game_date"]),
                              colmap={"outcome": "outcome", "p_market": "p_market", "group": "gid",
                                      "date": "date"},
                              liquidity="taker", fee_series="standard", stake="dollar", B=B_BOOT,
                              cluster_col="gid")
        no_edge = (1 - no_sub["y"].values.astype(float)) - (no_sub["no_ask"].values + no_sub["fee_no"].values)
        lo, hi, pv, bm = cluster_boot_delta(no_sub["game_id"].values, no_edge, seed=RNG_SEED)
        no_ceiling.update(hit_rate_no=float((1 - no_sub["y"]).mean()),
                          mean_no_ask=float(no_sub["no_ask"].mean()),
                          mean_ask_plus_fee=float((no_sub["no_ask"] + no_sub["fee_no"]).mean()),
                          edge_no_minus_cost=float(np.mean(no_edge)),
                          edge_ci95=[lo, hi], p_edge_le0=pv,
                          roi_post_fee=no_eval.get("roi_post_fee"),
                          roi_post_fee_ci95_cluster=no_eval.get("roi_post_fee_boot95_cluster"),
                          p_roi_le0=no_eval.get("p_value_roi_post_fee_le0"),
                          n_games=int(no_sub["game_id"].nunique()))

    # ---------- Underdog 2026 supplementary real-book walk-forward (weeks 8-15) ----------
    print("[nfl-03] Underdog 2026 walk-forward...", flush=True)
    # build map of underdog matches to feature rows
    ud_eval_rows = []
    for wk in range(8, 16):
        m_w = fit_model(pw, tw_model,
                        mask_player_upto({2023, 2024, 2025}, wk),
                        mask_team_upto({2023, 2024, 2025}, wk), PLAYER_FEATURES)
        fw = pw[(pw.season == 2026) & (pw.week == wk)].copy()
        pred_w = predict_model(m_w, fw).reset_index(drop=True)
        pred_w["_fidx"] = np.arange(len(pred_w))
        pmap = {}
        for _, r in pred_w.iterrows():
            pmap.setdefault((r["nn"], r["team"]), r["_fidx"])
        for _, ur in ud_match[ud_match["week"] == wk].iterrows():
            t = ur["team"]; nn = ur["nn"]
            j = pmap.get((nn, t))
            if j is None:
                continue
            fr = pred_w.iloc[j]
            udr = underdog.iloc[int(ur["ud_i"])]
            if pd.isna(udr["over_price"]):
                continue
            ud_eval_rows.append(dict(week=wk, event_id=udr["event_id"], game_id=fr["game_id"],
                                     game_date=fr["game_date"], player=udr["player"], team=t,
                                     position=fr["position"], p_model=float(fr["p_model"]),
                                     p_raw=float(fr["p_raw"]), y=int(fr["y_td"]),
                                     over_price=udr["over_price"], under_price=udr["under_price"],
                                     over_implied=udr["over_implied"], under_implied=udr["under_implied"],
                                     over_profit=udr["over_profit"], under_profit=udr["under_profit"]))
    udf = pd.DataFrame(ud_eval_rows)
    ud_res = dict(n=len(udf))
    if len(udf):
        ud_res["weeks"] = sorted(udf["week"].unique().tolist())
        ud_res["n_games"] = int(udf["game_id"].nunique())
        ud_res["hit_rate"] = float(udf["y"].mean())
        ud_res["mean_over_implied"] = float(udf["over_implied"].mean())
        ud_res["brier_model"] = float(brier(udf["p_model"].values, udf["y"].values))
        ud_res["brier_market_over_implied"] = float(brier(udf["over_implied"].values, udf["y"].values))
        ud_res["log_loss_model"] = float(logloss(udf["p_model"].values, udf["y"].values))
        ud_res["log_loss_market_over_implied"] = float(logloss(udf["over_implied"].values, udf["y"].values))
        ud_res["ece_model"] = float(ece_10(udf["p_model"].values, udf["y"].values))
        val_bu = (udf["y"].values - udf["over_implied"].values) ** 2 - (udf["y"].values - udf["p_model"].values) ** 2
        lo, hi, pv, bm = cluster_boot_delta(udf["game_id"].values, val_bu, seed=RNG_SEED)
        ud_res["delta_brier_vs_market"] = float(np.mean(val_bu))
        ud_res["delta_brier_vs_market_ci95"] = [lo, hi]
        ud_res["p_delta_brier_vs_market_le0"] = pv
        val_lu = -(udf["y"].values * np.log(np.clip(udf["over_implied"].values, 1e-6, 1 - 1e-6)) +
                   (1 - udf["y"].values) * np.log(1 - np.clip(udf["over_implied"].values, 1e-6, 1 - 1e-6))) + \
                  (udf["y"].values * np.log(np.clip(udf["p_model"].values, 1e-6, 1 - 1e-6)) +
                   (1 - udf["y"].values) * np.log(1 - np.clip(udf["p_model"].values, 1e-6, 1 - 1e-6)))
        lo2, hi2, pv2, bm2 = cluster_boot_delta(udf["game_id"].values, val_lu, seed=RNG_SEED)
        ud_res["delta_logloss_vs_market"] = float(np.mean(val_lu))
        ud_res["delta_logloss_vs_market_ci95"] = [lo2, hi2]
        ud_res["p_delta_logloss_vs_market_le0"] = pv2
        base_ud = float(pw[(mask_player_upto({2023, 2024, 2025}, 8)) & (pw["w_games"] > 0) & (pw.is_placeholder == 0)]["y_td"].mean())
        ud_res["base_rate"] = base_ud
        ud_res["brier_base"] = float(brier(np.full(len(udf), base_ud), udf["y"].values))
        # overall over ROI (real book, vig included; no Kalshi fee)
        profit_ud = udf["y"].values * (1 + udf["over_profit"].values) - 1.0
        lo3, hi3, pv3, bm3 = cluster_boot_ratio(udf["game_id"].values, profit_ud, np.ones(len(udf)), seed=RNG_SEED)
        ud_res["over_roi"] = float(np.mean(profit_ud))
        ud_res["over_roi_ci95_cluster"] = [lo3, hi3]
        ud_res["over_roi_p_le0"] = pv3
        # band 0.35-0.65 implied over
        ub = udf[(udf["over_implied"] >= 0.35) & (udf["over_implied"] <= 0.65)]
        ud_band = dict(n=int(len(ub)))
        if len(ub):
            edge_ub = ub["y"].values.astype(float) - ub["over_implied"].values
            lo4, hi4, pv4, bm4 = cluster_boot_delta(ub["game_id"].values, edge_ub, seed=RNG_SEED)
            profit_ub = ub["y"].values * (1 + ub["over_profit"].values) - 1.0
            lo5, hi5, pv5, bm5 = cluster_boot_ratio(ub["game_id"].values, profit_ub, np.ones(len(ub)), seed=RNG_SEED)
            ud_band.update(hit_rate=float(ub["y"].mean()),
                           mean_over_implied=float(ub["over_implied"].mean()),
                           edge_hit_minus_implied=float(np.mean(edge_ub)),
                           edge_ci95=[lo4, hi4], p_edge_le0=pv4,
                           over_roi=float(np.mean(profit_ub)),
                           over_roi_ci95=[lo5, hi5], p_roi_le0=pv5,
                           n_games=int(ub["game_id"].nunique()))
        ud_res["yes_band_035_065"] = ud_band
        # under NO ceiling: under_implied >=0.80
        un = udf[udf["under_implied"].notna() & (udf["under_implied"] >= 0.80)]
        ud_no = dict(n=int(len(un)))
        if len(un):
            profit_un = (1 - un["y"].values) * (1 + un["under_profit"].values) - 1.0
            lo6, hi6, pv6, bm6 = cluster_boot_ratio(un["game_id"].values, profit_un, np.ones(len(un)), seed=RNG_SEED)
            ud_no.update(hit_rate_no=float((1 - un["y"]).mean()),
                         mean_under_implied=float(un["under_implied"].mean()),
                         under_roi=float(np.mean(profit_un)),
                         under_roi_ci95=[lo6, hi6], p_roi_le0=pv6,
                         n_games=int(un["game_id"].nunique()))
        ud_res["no_ceiling"] = ud_no
        ud_res["paired_over_under"] = int((udf["under_implied"].notna()).sum())

    # ---------- Vulture ablation on F1+F2 ----------
    print("[nfl-03] ablation...", flush=True)
    fcols_nov = [c for c in PLAYER_FEATURES if c not in VULTURE_COLS]
    m1n = fit_model(pw, tw_model, mask_player_seasons(pw, F1_tr_s), mask_team_seasons(tw_model, F1_tr_s), fcols_nov)
    p1n = predict_model(m1n, test_f1)
    m2n = fit_model(pw, tw_model, mask_player_seasons(pw, F2_tr_s), mask_team_seasons(tw_model, F2_tr_s), fcols_nov)
    p2n = predict_model(m2n, test_f2)
    ab_df = pd.concat([
        pd.DataFrame(dict(game_id=pred_f1["game_id"].values, y=pred_f1["y_td"].values,
                          full=pred_f1["p_model"].values, nov=p1n["p_model"].values, fold="F1")),
        pd.DataFrame(dict(game_id=pred_f2["game_id"].values, y=pred_f2["y_td"].values,
                          full=pred_f2["p_model"].values, nov=p2n["p_model"].values, fold="F2")),
    ], ignore_index=True)
    ab_val = (ab_df["y"].values - ab_df["nov"].values) ** 2 - (ab_df["y"].values - ab_df["full"].values) ** 2
    lo, hi, pv, bm = cluster_boot_delta(ab_df["game_id"].values, ab_val, seed=RNG_SEED)
    ablation = dict(n=int(len(ab_df)), brier_full=float(brier(ab_df["full"].values, ab_df["y"].values)),
                    brier_no_vulture=float(brier(ab_df["nov"].values, ab_df["y"].values)),
                    delta_brier_full_minus_novulture=float(np.mean(ab_val)),
                    delta_ci95=[lo, hi], p_le0=pv)

    # ---------- pre-registered cells (<=12) & BH/Holm ----------
    cells = [
        dict(cell_id="C01_F1_brier_vs_base", fold="F1", metric="delta_brier_vs_base",
             estimate=res_f1.get("delta_brier_vs_base"), ci95=res_f1.get("delta_brier_vs_base_ci95"),
             p_value=res_f1.get("p_delta_brier_vs_base_le0"), n=res_f1["n"],
             direction="model Brier < base-rate Brier"),
        dict(cell_id="C02_F2_brier_vs_base", fold="F2", metric="delta_brier_vs_base",
             estimate=res_f2.get("delta_brier_vs_base"), ci95=res_f2.get("delta_brier_vs_base_ci95"),
             p_value=res_f2.get("p_delta_brier_vs_base_le0"), n=res_f2["n"],
             direction="model Brier < base-rate Brier"),
        dict(cell_id="C03_F3_brier_vs_market", fold="F3", metric="delta_brier_vs_market",
             estimate=f3_mk.get("delta_brier_vs_market"), ci95=f3_mk.get("delta_brier_vs_market_ci95"),
             p_value=f3_mk.get("p_delta_brier_vs_market_le0"), n=f3_mk["n"],
             direction="model Brier < market-mid Brier"),
        dict(cell_id="C04_F3_logloss_vs_market", fold="F3", metric="delta_logloss_vs_market",
             estimate=f3_mk.get("delta_logloss_vs_market"), ci95=f3_mk.get("delta_logloss_vs_market_ci95"),
             p_value=f3_mk.get("p_delta_logloss_vs_market_le0"), n=f3_mk["n"],
             direction="model log-loss < market log-loss"),
        dict(cell_id="C05_F3_ece_le_0.03", fold="F3", metric="ece_10bin",
             estimate=f3_mk.get("ece_model"), ci95=f3_mk.get("ece_10bin_ci95"),
             p_value=f3_mk.get("p_ece_gt_0.03"), n=f3_mk["n"],
             direction="ECE(model) <= 0.03 (p = bootstrap P(ECE>0.03))"),
        dict(cell_id="C06_F3_yes_band_edge", fold="F3", metric="hit_rate_minus_ask_plus_fee",
             estimate=band_f3.get("edge_hit_minus_cost"), ci95=band_f3.get("edge_ci95"),
             p_value=band_f3.get("p_edge_le0"), n=band_f3.get("n", 0),
             direction="0.35<=yes_ask<=0.65 YES hit rate > mean(ask+fee), n>=50"),
        dict(cell_id="C07_F3_no_ceiling_roi", fold="F3", metric="roi_post_fee",
             estimate=no_ceiling.get("roi_post_fee"), ci95=no_ceiling.get("roi_post_fee_ci95_cluster"),
             p_value=no_ceiling.get("p_roi_le0"), n=no_ceiling.get("n", 0),
             direction="NO ask>=0.80 post-fee OOS ROI > 0"),
        dict(cell_id="C08_UD_brier_vs_market", fold="UD2026", metric="delta_brier_vs_market",
             estimate=ud_res.get("delta_brier_vs_market"), ci95=ud_res.get("delta_brier_vs_market_ci95"),
             p_value=ud_res.get("p_delta_brier_vs_market_le0"), n=ud_res.get("n", 0),
             direction="model Brier < Underdog over-implied Brier"),
        dict(cell_id="C09_UD_yes_band_edge", fold="UD2026", metric="hit_rate_minus_implied",
             estimate=ud_res.get("yes_band_035_065", {}).get("edge_hit_minus_implied"),
             ci95=ud_res.get("yes_band_035_065", {}).get("edge_ci95"),
             p_value=ud_res.get("yes_band_035_065", {}).get("p_edge_le0"),
             n=ud_res.get("yes_band_035_065", {}).get("n", 0),
             direction="0.35<=implied<=0.65 over hit rate > implied, n>=50"),
        dict(cell_id="C10_UD_no_ceiling_roi", fold="UD2026", metric="under_roi",
             estimate=ud_res.get("no_ceiling", {}).get("under_roi"),
             ci95=ud_res.get("no_ceiling", {}).get("under_roi_ci95"),
             p_value=ud_res.get("no_ceiling", {}).get("p_roi_le0"),
             n=ud_res.get("no_ceiling", {}).get("n", 0),
             direction="Underdog under implied>=0.80 ROI > 0"),
        dict(cell_id="C11_vulture_ablation", fold="F1+F2", metric="delta_brier_full_minus_novulture",
             estimate=ablation.get("delta_brier_full_minus_novulture"), ci95=ablation.get("delta_ci95"),
             p_value=ablation.get("p_le0"), n=ablation.get("n", 0),
             direction="vulture features improve Brier (F1+F2)"),
        dict(cell_id="C12_F3_brier_vs_base", fold="F3", metric="delta_brier_vs_base",
             estimate=f3_mk.get("delta_brier_vs_base"), ci95=f3_mk.get("delta_brier_vs_base_ci95"),
             p_value=f3_mk.get("p_delta_brier_vs_base_le0"), n=f3_mk["n"],
             direction="F3 model Brier < base-rate Brier"),
    ]
    cells = bh_holm(cells)

    # ---------- verdict ----------
    c06 = next(c for c in cells if c["cell_id"] == "C06_F3_yes_band_edge")
    c07 = next(c for c in cells if c["cell_id"] == "C07_F3_no_ceiling_roi")
    f1_edge = band_stats.get("F1", {}).get("edge")
    f2_edge = band_stats.get("F2", {}).get("edge")
    yes_lock_pass = bool(
        band_f3.get("n", 0) >= 50 and band_f3.get("edge_hit_minus_cost") is not None and
        band_f3["edge_hit_minus_cost"] > 0 and band_f3["edge_ci95"][0] > 0 and
        c06.get("q_bh", 1.0) <= 0.05 and f1_edge is not None and f2_edge is not None and
        f1_edge > 0 and f2_edge > 0)
    no_ceiling_pass = bool(no_ceiling.get("roi_post_fee") is not None and
                           no_ceiling["roi_post_fee"] > 0 and
                           no_ceiling.get("roi_post_fee_ci95_cluster") and
                           no_ceiling["roi_post_fee_ci95_cluster"][0] > 0)
    verdict = "EDGE" if yes_lock_pass else "NO EDGE"
    no_verdict = "NO CEILING PASS" if no_ceiling_pass else "AVOID ATD NO stands"

    # ---------- save OOS predictions ----------
    oos_parts = []
    cols_out = ["season", "week", "game_id", "game_date", "player_id", "player_display_name", "position",
                "team", "opponent_team", "y_td", "p_model", "p_raw", "w_games", "is_placeholder"]
    for fold, d in (("F1_test2024", pred_f1), ("F2_test2025", pred_f2)):
        dd = d[[c for c in cols_out if c in d.columns]].copy()
        dd["fold"] = fold
        dd["market_price"] = np.nan
        oos_parts.append(dd)
    dd = kf.copy()
    dd["fold"] = "F3_kalshi_2026wk15"
    dd["y_td"] = dd["y"]
    dd["market_price"] = dd["yes_ask"]
    oos_parts.append(dd[[c for c in cols_out + ["fold", "market_price"] if c in dd.columns]])
    if len(udf):
        ddu = udf.copy()
        ddu["fold"] = "UD2026_walkforward"
        ddu["y_td"] = ddu["y"]
        ddu["market_price"] = ddu["over_implied"]
        oos_parts.append(ddu[[c for c in cols_out + ["fold", "market_price"] if c in ddu.columns]])
    oos = pd.concat(oos_parts, ignore_index=True)
    oos.to_parquet(OUT_PREDS, index=False)

    # ---------- metadata ----------
    # F3 coverage honestly: KXNFLTD not in recorder
    meta = dict(
        study="01_NFL-03", title="Anytime TD walk-forward: red-zone / inside-10 / inside-5 usage, Goal-Line Vulture Index, implied team total",
        generated_utc=datetime.now(timezone.utc).isoformat(),
        runtime_sec=round(time.time() - t0, 1),
        data_provenance=dict(
            pbp_2023_2025="research/nfl_specialist/ns9_cos028/raw/play_by_play_{2023,2024,2025}.csv.gz (REG)",
            pbp_2026="/workspace/nfl_td_1217/pbp2026.csv (REG weeks 1-14)",
            weekly_stats="data/raw/nfl_week_{2023,2024,2025,2026}.csv (REG; 2026 through week 15)",
            games="data/raw/nfl_games.csv (2023-2026 REG; closing spread_line/total_line)",
            snap_counts="data/raw/nfl_v2/snap_counts_{2023..2026}.csv (REG; offense_pct lagged only)",
            kalshi_atttd="KXNFLTD 1+ real asks from /workspace/nfl_td_1217/kalshi_td4.json (Dec 17 2026 capture)",
            underdog_quotes="data/master.db (?mode=ro) quotes market='PROP:player_anytime_td' line=0.5 pregame=1 (captured 2026 weeks 7-16; walk-forward evaluates weeks 8-15)",
            label_rule="anytime TD = rushing_tds + receiving_tds >= 1 (return / special-teams TDs excluded; matches KXNFLTD rules_primary 'scores at least 1+ touchdowns', fake-punt/FG special teams TD excluded)",
            clean_table_01_nfl_01="not present on disk at run time; features built directly from PBP + snap counts + games"
        ),
        feature_columns=PLAYER_FEATURES,
        vulture_columns=VULTURE_COLS,
        leakage_guard=dict(
            lag_rule="all player/team/defense features use only (season<target) or (season==target and week<target_week); prior seasons weighted 0.5^season_gap",
            same_game_cols_used=[],
            forbidden_cols_not_used=["wopr", "target_share", "air_yards_share", "snap_pct_current_week", "same-game carries/targets"],
            target_week="prediction uses only pregame spread/total/implied total for context"
        ),
        f3_coverage=dict(
            kalshi_series="KXNFLTD", strike_1plus_markets=stats["kalshi_n1"],
            player_1plus_markets=len(kalshi_player), dst_markets_excluded=stats["kalshi_n1"] - len(kalshi_player),
            kalshi_snapshot_files=4, kalshi_snapshot_capture_dates=1,
            kalshi_snapshot_capture_date="2026-12-17 (4 snapshots 09:44-09:59 UTC; td4 latest used)",
            kalshi_price_changes_vs_td4=stats["kalshi_changed"],
            kalshi_events=16, kalshi_game_dates=["2026-12-17", "2026-12-19", "2026-12-20", "2026-12-21"],
            n_stats_matched=stats["n_stats_match"], n_snap_only_played=stats["n_snap_only"],
            n_unresolvable_dnp_excluded=stats["n_unres"],
            n_non_skill_market_excluded=n_non_skill,
            n_mapped_to_features=int(len(kf)), n_spread_gt_005_excluded=int((~kf["spread_ok"]).sum()),
            n_resolvable_spread_ok=int(len(kf_valid)),
            n_band_035_065=int(len(kf_band)),
            recorder_note="KXNFLTD is NOT captured by data/snapshots.db (kalshi_ladder_snapshot/kalshi_offer_capture) or quote_time_log; research/forward_tracker/results.jsonl has 0 KXNFLTD rows. Real Kalshi ATTD asks exist only in the Dec-17 /workspace/nfl_td_1217 captures. Flag missing KXNFLTD capture to recorder owner.",
            dnp_void_handling="players with no week-15 stats row and no week-15 snap-count row excluded as DNP/inactive (not counted as 0); players with snap-count participation but 0 recorded stats counted y=0"
        ),
        guardrails=dict(
            cos064_g1_synthetic_ask_banned=True,
            cos064_g1_note="no translated_main_fair rows; F1/F2 have no ATTD market prices (Underdog quotes only exist from 2026-10-21; odds_hist.db has no touchdown market) so ROI is not measurable on F1/F2; F3 uses real Kalshi asks; Underdog 2026 uses real two-sided American odds (vig included, no Kalshi ceil fee)",
            fees="taker exact ceil(0.07*P*(1-P)*100)/100 on Kalshi F3; maker ceil(0.0175*P*(1-P)*100)/100 not claimed",
            cos064_g3_maker_sim="no maker-ROI claim made; default evaluation is taker at the ask; fbq404_work/shadow_sim.parquet contains no KXNFLTD rows (series NCAAB/NBA/NHL only), so maker fill-conditional adverse-selection sim is not applicable to this series",
            cos064_g2_et_join="weekly stats game_id joins are direct (no UTC timestamp slicing used); Kalshi event ticker teams mapped to nfl_games 2026 week-15 game_id"
        )
    )

    out = dict(
        meta=meta,
        model_spec="Stage1 team TD Poisson (implied total, team prior scoring/RZ rate, opponent prior RZ TD allowed & rush/pass allowed split, home, total); Stage2 player TD Poisson with log(lambda_team) offset on lagged usage/vulture features; P(>=1)=1-exp(-lambda_p) with train-only Platt calibration.",
        fold_results=dict(
            F1_test2024=res_f1,
            F2_test2025=res_f2,
            F3_kalshi_2026wk15=dict(
                market_vs_model=f3_mk,
                yes_all_resolvable=dict(n=int(len(kf_valid)),
                                        hit_rate=float(kf_valid["y"].mean()),
                                        mean_yes_ask=float(kf_valid["yes_ask"].mean()),
                                        mean_yes_ask_plus_fee=float((kf_valid["yes_ask"] + kf_valid["fee_yes"]).mean()),
                                        roi_post_fee=all_yes_eval.get("roi_post_fee"),
                                        roi_post_fee_ci95_cluster=all_yes_eval.get("roi_post_fee_boot95_cluster"),
                                        p_roi_le0=all_yes_eval.get("p_value_roi_post_fee_le0")),
                yes_hidden_lock_band=band_f3,
                yes_model_selected_band_secondary=model_sel_f3,
                no_ceiling=no_ceiling,
                band_consistency_F1_F2=band_stats,
                kalshi_market_summary=dict(
                    n_total_player_1plus=int(len(kf)),
                    hit_rate_overall=float(kf["y"].mean()),
                    mean_yes_ask=float(kf["yes_ask"].mean()),
                    mean_fee_yes=float(kf["fee_yes"].mean()),
                    spread_gt_0_05=int((~kf["spread_ok"]).sum())
                )
            ),
            underdog_2026_walkforward=ud_res,
            vulture_ablation=ablation
        ),
        pre_registered_cells=cells,
        gate=dict(
            yes_hidden_lock_pass=yes_lock_pass,
            yes_hidden_lock_requirements=dict(
                f3_n_ge_50=bool(band_f3.get("n", 0) >= 50),
                f3_edge_gt_0=bool((band_f3.get("edge_hit_minus_cost") or -1) > 0),
                f3_ci_lo_gt_0=bool((band_f3.get("edge_ci95") or [0])[0] is not None and band_f3["edge_ci95"][0] > 0),
                bh_q_le_0_05=bool(c06.get("q_bh", 1.0) <= 0.05),
                f1_sign_positive=bool(f1_edge is not None and f1_edge > 0),
                f2_sign_positive=bool(f2_edge is not None and f2_edge > 0)
            ),
            no_ceiling_pass=no_ceiling_pass,
            no_side_verdict=no_verdict,
            verdict=verdict
        ),
        artifacts=dict(
            script=os.path.relpath(__file__, ROOT) if "__file__" in globals() else "research/freebuff_runs/" + PREFIX + ".py",
            report="research/freebuff_runs/" + PREFIX + ".md",
            metrics="research/freebuff_runs/" + PREFIX + ".json",
            oos_predictions="research/freebuff_runs/nfl-03_attd_oos_predictions.parquet"
        ),
        disk_hygiene=dict(oos_predictions_will_be_removed_if_not_edge=verdict != "EDGE")
    )

    out_json = safe_out(OUT_JSON)
    out_md = safe_out(OUT_MD)
    with open(out_json, "w") as f:
        json.dump(out, f, indent=1, default=float)

    # ---------- markdown report ----------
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

    md = []
    md.append("# 01_NFL-03: Anytime TD (ATTD) full-season walk-forward — red-zone / inside-10 / inside-5 usage, Goal-Line Vulture Index, implied team total\n")
    md.append("Research only. Zero live wiring. Live DBs read-only (`file:...?mode=ro`). No bets, orders, external sends. Local `nice -n 15` run.\n")
    md.append("Generated: %s\n" % meta["generated_utc"])
    md.append("**Verdict: %s**\n" % verdict)
    md.append("- YES HIDDEN LOCK: %s" % ("PASS" if yes_lock_pass else "FAIL"))
    md.append("- NO ceiling: %s" % no_verdict)
    md.append("- Kalshi F3 real-ask coverage: 1 capture date (Dec 17 2026), 16 events over 4 slate dates (Dec 17-21), %d player 1+ markets, %d resolvable (spread<=0.05), n_band=%d\n" % (
        len(kalshi_player), len(kf_valid), band_f3.get("n", 0)))
    md.append("## 1. Data, label rule and leakage guard\n")
    md.append("- Label: anytime TD = `rushing_tds + receiving_tds >= 1` (return and special-teams TDs excluded; matches `KXNFLTD` `rules_primary`: \"scores at least 1+ touchdowns\", fake-punt/FG special teams TD excluded).")
    md.append("- PBP: 2023-2025 nflverse `play_by_play_{2023,2024,2025}.csv.gz` (REG) from `research/nfl_specialist/ns9_cos028/raw/`; 2026 `/workspace/nfl_td_1217/pbp2026.csv` (REG weeks 1-14).")
    md.append("- Weekly stats: `data/raw/nfl_week_2023..2026.csv` (REG; 2026 through week 15). Games/spreads/totals: `data/raw/nfl_games.csv`. Snap counts: `data/raw/nfl_v2/snap_counts_2023..2026.csv`.")
    md.append("- All features strictly `week < target_week` (or prior season, weight `0.5^season_gap`). Same-game usage/snap/target shares are never used; pregame spread/total/implied total are the only current-game inputs. No 01_NFL-01 clean table existed at run time, so features were built directly from PBP + snap counts + games.")
    md.append("- Features (%d): %s. Goal-Line Vulture Index cols: %s.\n" % (
        len(PLAYER_FEATURES), ", ".join(PLAYER_FEATURES), ", ".join(VULTURE_COLS)))
    md.append("## 2. Model\n")
    md.append("- Stage 1 (team TDs): Poisson GLM on train team-games only: `team_tds ~ implied_team_total + team_spread + total_line + home + abs_spread + prior team TD/g + prior team RZ TD rate + opponent prior RZ TD allowed rate + opponent prior rush/pass TD allowed + prior games`.")
    md.append("- Stage 2 (player share): Poisson GLM with `log(lambda_team)` offset on lagged player usage + red-zone/inside-10/inside-5 carry & target shares + goal-line vulture features + position + opponent defensive priors; `P(>=1)=1-exp(-lambda_p)`, Platt-calibrated on train rows only.\n")
    md.append("## 3. Walk-forward results (B=%d game-clustered CIs)\n" % B_BOOT)
    md.append("| Fold | n | n_games | Hit rate | Base rate | Brier model | Brier market | Brier base | ΔBrier vs base [95% CI] | LogLoss model | LogLoss market | ECE model |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    md.append("| F1 test 2024 | %d | %d | %.4f | %.4f | %.4f | n/a | %.4f | %s %s | %.4f | n/a | %.4f |" % (
        res_f1["n"], res_f1["n_games"], res_f1["hit_rate"], res_f1.get("base_rate", float("nan")),
        res_f1["brier"], res_f1.get("brier_base", float("nan")), fmt(res_f1.get("delta_brier_vs_base")),
        fmt(res_f1.get("delta_brier_vs_base_ci95")), res_f1["log_loss"], res_f1["ece_10bin"]))
    md.append("| F2 test 2025 | %d | %d | %.4f | %.4f | %.4f | n/a | %.4f | %s %s | %.4f | n/a | %.4f |" % (
        res_f2["n"], res_f2["n_games"], res_f2["hit_rate"], res_f2.get("base_rate", float("nan")),
        res_f2["brier"], res_f2.get("brier_base", float("nan")), fmt(res_f2.get("delta_brier_vs_base")),
        fmt(res_f2.get("delta_brier_vs_base_ci95")), res_f2["log_loss"], res_f2["ece_10bin"]))
    md.append("| F3 Kalshi 2026 wk15 | %d | %d | %.4f | %.4f | %.4f | %.4f | %.4f | %s %s | %.4f | %.4f | %.4f |" % (
        f3_mk["n"], f3_mk["n_games"], f3_mk["hit_rate"], f3_mk.get("base_rate", float("nan")),
        f3_mk["brier_model"], f3_mk["brier_market"], f3_mk.get("brier_base", float("nan")),
        fmt(f3_mk.get("delta_brier_vs_base")), fmt(f3_mk.get("delta_brier_vs_base_ci95")),
        f3_mk["log_loss_model"], f3_mk["log_loss_market"], f3_mk["ece_model"]))
    md.append("\n- F1/F2 have no historical real ATTD market prices (Underdog quotes start 2026-10-21; `odds_hist.db` has no touchdown market), so ROI is not measurable on F1/F2; they score calibration vs base rate.")
    md.append("- F3 market comparison uses `p_mid=(yes_bid+yes_ask)/2`; vs ask: Brier model %.4f vs ask %.4f; log-loss model %.4f vs ask %.4f. ΔBrier vs market %s %s (p_le0=%s); ΔLogLoss vs market %s %s (p_le0=%s). ECE %s CI %s (bootstrap P(ECE>0.03)=%s).\n" % (
        f3_mk["brier_model"], f3_mk["brier_market_ask"], f3_mk["log_loss_model"], f3_mk["log_loss_market_ask"],
        fmt(f3_mk.get("delta_brier_vs_market")), fmt(f3_mk.get("delta_brier_vs_market_ci95")),
        fmt(f3_mk.get("p_delta_brier_vs_market_le0")),
        fmt(f3_mk.get("delta_logloss_vs_market")), fmt(f3_mk.get("delta_logloss_vs_market_ci95")),
        fmt(f3_mk.get("p_delta_logloss_vs_market_le0")),
        fmt(f3_mk.get("ece_model")), fmt(f3_mk.get("ece_10bin_ci95")), fmt(f3_mk.get("p_ece_gt_0.03"))))
    md.append("## 4. F3 Kalshi real asks (Dec-17 capture, 2026 week 15)\n")
    md.append("- Coverage: `kalshi_td{,2,3,4}.json` are 4 snapshots on the same capture date (2026-12-17 09:44-09:59 UTC); latest `kalshi_td4.json` used. Price changes vs td4: %s. 16 events (all 16 week-15 games), 4 slate dates (Dec 17-21)." % stats["kalshi_changed"])
    md.append("- 1+ markets: %d total; %d player markets + %d D/ST markets excluded (team defense, not player ATTD)." % (
        stats["kalshi_n1"], len(kalshi_player), stats["kalshi_n1"] - len(kalshi_player)))
    md.append("- Outcomes: %d matched to week-15 weekly stats rows (%d non-skill-position market excluded from skill features), %d snap-count-only (played, 0 stats -> y=0), %d DNP/unresolvable excluded (void). Spread>0.05 excluded: %d. Resolvable spread<=0.05: %d. Mapped to skill feature table: %d." % (
        stats["n_stats_match"], n_non_skill, stats["n_snap_only"], stats["n_unres"],
        int((~kf["spread_ok"]).sum()), len(kf_valid), len(kf)))
    md.append("- **Recorder note**: `KXNFLTD` is NOT captured by `data/snapshots.db` or `quote_time_log`; `forward_tracker/results.jsonl` has 0 `KXNFLTD` rows. Real Kalshi ATTD asks exist only in the Dec-17 `/workspace/nfl_td_1217` captures. Flag the missing `KXNFLTD` recorder capture to Grok Bot.\n")
    md.append("### YES hidden lock — pre-registered subset: all player 1+ with 0.35 <= yes_ask <= 0.65 and spread <= 0.05\n")
    md.append("- n=%s, games=%s, hit rate %.4f, mean yes_ask %.4f, mean ceil fee %.4f, mean(ask+fee) %.4f." % (
        fmt(band_f3.get("n")), fmt(band_f3.get("n_games")), band_f3.get("hit_rate", float("nan")),
        band_f3.get("mean_yes_ask", float("nan")), float((kf_band["fee_yes"].mean() if len(kf_band) else float("nan"))),
        band_f3.get("mean_ask_plus_fee", float("nan"))))
    md.append("- Hit rate − mean(ask+fee) = %s, 95%% CI %s, p_le0=%s. Post-fee ROI (taker, flat $1) = %s, cluster CI %s, p_le0=%s." % (
        fmt(band_f3.get("edge_hit_minus_cost")), fmt(band_f3.get("edge_ci95")), fmt(band_f3.get("p_edge_le0")),
        fmt(band_f3.get("roi_post_fee")), fmt(band_f3.get("roi_post_fee_ci95_cluster")), fmt(band_f3.get("p_roi_le0"))))
    md.append("- All resolvable YES (taker, flat $1, exact ceil fee): hit %.4f, mean(ask+fee) %.4f, ROI post-fee %s, cluster CI %s, p_le0 %s." % (
        float(kf_valid["y"].mean()), float((kf_valid["yes_ask"] + kf_valid["fee_yes"]).mean()),
        fmt(all_yes_eval.get("roi_post_fee")), fmt(all_yes_eval.get("roi_post_fee_boot95_cluster")),
        fmt(all_yes_eval.get("p_value_roi_post_fee_le0"))))
    md.append("- Model-selected band subset (p_model >= yes_ask+fee, secondary): %s." % json.dumps(model_sel_f3))
    md.append("- F1/F2 band consistency proxy (model probability in 0.35-0.65; no real asks exist): F1 %s; F2 %s.\n" % (
        json.dumps(band_stats.get("F1")), json.dumps(band_stats.get("F2"))))
    md.append("### NO ceiling (real NO asks, taker, exact ceil fee)\n")
    md.append("- NO ask >= 0.80 subset: n=%s, no hit rate %.4f, mean no_ask %.4f, mean(no_ask+fee) %.4f, ROI post-fee %s, cluster CI %s, p_le0 %s. Edge CI %s." % (
        fmt(no_ceiling.get("n")), no_ceiling.get("hit_rate_no", float("nan")),
        no_ceiling.get("mean_no_ask", float("nan")), no_ceiling.get("mean_ask_plus_fee", float("nan")),
        fmt(no_ceiling.get("roi_post_fee")), fmt(no_ceiling.get("roi_post_fee_ci95_cluster")),
        fmt(no_ceiling.get("p_roi_le0")), fmt(no_ceiling.get("edge_ci95"))))
    md.append("- Prior context: naive ATD NO at ask>=0.80 lost -5.33%% (Wk12-15, n=9) and -5.39%% full-2026 (n=26) (`N-D`, CoS-065). Here: %s.\n" % no_verdict)
    md.append("## 5. Underdog 2026 real-book supplementary walk-forward (weeks 8-15)\n")
    if len(udf):
        md.append("- Rows: %d (real two-sided Underdog quotes, vig included; no Kalshi ceil fee). Matched stats=%d, snap-only=%d, excluded unmatched/DNP=%d." % (
            ud_res["n"], stats["ud_stats"], stats["ud_snap"], stats["ud_unres"]))
        md.append("- Hit rate %.4f vs mean over-implied %.4f. Brier model %.4f vs over-implied %.4f (Δ %s, CI %s, p_le0 %s); log-loss model %.4f vs market %.4f; ECE model %.4f." % (
            ud_res["hit_rate"], ud_res["mean_over_implied"],
            ud_res["brier_model"], ud_res["brier_market_over_implied"],
            fmt(ud_res.get("delta_brier_vs_market")), fmt(ud_res.get("delta_brier_vs_market_ci95")),
            fmt(ud_res.get("p_delta_brier_vs_market_le0")), ud_res["log_loss_model"],
            ud_res["log_loss_market_over_implied"], ud_res["ece_model"]))
        md.append("- Over ROI (post-vig, $1 flat): %s CI %s p_le0 %s; band 0.35-0.65 implied: %s." % (
            fmt(ud_res.get("over_roi")), fmt(ud_res.get("over_roi_ci95_cluster")),
            fmt(ud_res.get("over_roi_p_le0")), json.dumps(ud_res.get("yes_band_035_065"))))
        md.append("- Under NO ceiling (under implied>=0.80, paired quotes only): %s.\n" % json.dumps(ud_res.get("no_ceiling")))
    md.append("## 6. Pre-registered cells (<=12) with BH/Holm\n")
    md.append("| Cell | Fold | n | Estimate | 95% CI | p (one-sided) | BH q | Holm p |")
    md.append("|---|---|---|---|---|---|---|---|")
    for c in cells:
        md.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            c["cell_id"], c["fold"], c["n"], fmt(c.get("estimate")), fmt(c.get("ci95")),
            fmt(c.get("p_value"), 5), fmt(c.get("q_bh"), 5), fmt(c.get("p_holm"), 5)))
    md.append("\n## 7. Goal-Line Vulture ablation (F1+F2 pooled)\n")
    md.append("- Brier with vulture features %.4f vs without %.4f; Δ(full − no-vulture) = %s, CI %s, p_le0 %s.\n" % (
        ablation["brier_full"], ablation["brier_no_vulture"],
        fmt(ablation.get("delta_brier_full_minus_novulture")), fmt(ablation.get("delta_ci95")),
        fmt(ablation.get("p_le0"))))
    md.append("## 8. Pass/fail gate\n")
    md.append("- `YES HIDDEN LOCK`: %s. Requirements: F3 n>=50=%s, F3 edge>0=%s, F3 CI lo>0=%s, BH q<=0.05=%s, F1 sign>0=%s, F2 sign>0=%s." % (
        "PASS" if yes_lock_pass else "FAIL",
        out["gate"]["yes_hidden_lock_requirements"]["f3_n_ge_50"],
        out["gate"]["yes_hidden_lock_requirements"]["f3_edge_gt_0"],
        out["gate"]["yes_hidden_lock_requirements"]["f3_ci_lo_gt_0"],
        out["gate"]["yes_hidden_lock_requirements"]["bh_q_le_0_05"],
        out["gate"]["yes_hidden_lock_requirements"]["f1_sign_positive"],
        out["gate"]["yes_hidden_lock_requirements"]["f2_sign_positive"]))
    md.append("- `NO CEILING`: %s (NO subset post-fee ROI CI > 0 required; otherwise `AVOID ATD NO` stands)." % no_verdict)
    if verdict != "EDGE":
        md.append("\n## 9. Why it missed\n")
        md.append("- Red-zone / inside-5 / vulture features do not add enough beyond the real market price; the F3 Kalshi band hit rate does not clear mean(ask+fee) with a positive cluster CI.")
        md.append("- F3 is a single Dec-17 capture of one week (16 games), so game-clustered CIs are wide and maker/multi-date recorder coverage for KXNFLTD does not exist.")
        md.append("- F1/F2 have no historical real ATTD book prices, so ROI cannot be measured on those folds; calibration vs base rate does not require market edge.")
        md.append("- Naive lagged usage overweights role volatility: backups/committee RBs and goal-line vultures change week to week.")
        md.append("\n## 10. Next hypothesis\n")
        md.append("- Add pregame injury/designation signals (rb1_out, practice participation) and team-level pass/run TD mix inside-10 to separate vulture vs lead roles; require multi-week KXNFLTD recorder capture (flag to Grok Bot) before re-testing the YES hidden lock with n>=50 over 15+ dates.")
        md.append("- Test hierarchical Bayesian shrinkage of player shares toward position/team prior with explicit DNP probability (inactive players excluded before pricing), and re-run maker fill-conditional sim only if KXNFLTD enters shadow_quotes.")
    md.append("\n## 11. Artifacts\n")
    md.append("- Script: `research/freebuff_runs/%s.py`" % PREFIX)
    md.append("- Metrics: `research/freebuff_runs/%s.json`" % PREFIX)
    md.append("- Report: `research/freebuff_runs/%s.md`" % PREFIX)
    if verdict != "EDGE":
        md.append("- OOS predictions parquet removed per DISK HYGIENE (NOT a certified EDGE winner).")
    else:
        md.append("- OOS predictions: `research/freebuff_runs/nfl-03_attd_oos_predictions.parquet`")

    with open(out_md, "w") as f:
        f.write("\n".join(md) + "\n")

    # disk hygiene: remove non-winner raw prediction dump
    if verdict != "EDGE" and os.path.exists(OUT_PREDS):
        os.remove(OUT_PREDS)

    print("[nfl-03] verdict=%s yes_lock=%s no_ceiling=%s" % (verdict, yes_lock_pass, no_ceiling_pass), flush=True)
    print("[nfl-03] F1 brier %.4f base %.4f | F2 brier %.4f base %.4f | F3 brier_model %.4f brier_mid %.4f" % (
        res_f1["brier"], res_f1.get("brier_base", float("nan")),
        res_f2["brier"], res_f2.get("brier_base", float("nan")),
        f3_mk["brier_model"], f3_mk["brier_market"]), flush=True)
    print("[nfl-03] F3 band n=%s edge=%s ci=%s p=%s | NO n=%s roi=%s ci=%s" % (
        band_f3.get("n"), fmt(band_f3.get("edge_hit_minus_cost")),
        fmt(band_f3.get("edge_ci95")), fmt(band_f3.get("p_edge_le0")),
        no_ceiling.get("n"), fmt(no_ceiling.get("roi_post_fee")),
        fmt(no_ceiling.get("roi_post_fee_ci95_cluster"))), flush=True)
    print("[nfl-03] wrote %s and %s in %.1fs" % (out_json, out_md, time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
