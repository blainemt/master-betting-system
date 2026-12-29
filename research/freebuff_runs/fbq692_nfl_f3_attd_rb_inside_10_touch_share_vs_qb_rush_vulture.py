#!/usr/bin/env python3
"""FBQ-692: NFL ATTD Sharp Filter -- Separating Pure Goal-Line Bellcows
(low QB-rush / backup vulture risk) from Vultured Backfields on 35-65c YES
and 83-95c NO KXNFLTD (1+ anytime TD) real asks.

Research only. Zero live wiring. No bets/orders/APIs/secrets.
Reads only local data: data/raw NFL weekly stats/games/snap counts,
research/nfl_specialist PBP 2023-2026, read-only SQLite data/odds_hist.db
(?mode=ro), research/freebuff_runs/fbq404_work/shadow_sim.parquet via
maker_fill_simulator.py, research/model_continuous/quote_time_log parquet,
research/forward_tracker/results.jsonl, research/strategy_lab/exp254_forward
snaps/results (Dec 10 + Dec 25 real KXNFLTD asks), and the Dec-17 2026
KXNFLTD real-ask capture (/workspace/nfl_td_1217/kalshi_td4.json) used as a
supplementary F3 diagnostic because KXNFLTD is absent from quote_time_log
and results.jsonl. Writes only inside research/freebuff_runs/.

CoS-064 guardrails:
  1. Zero translated_main_fair / synthetic fair==ask rows. Historical real-vig
     ATTD rows in odds_hist.db and fs_parlay_legs.parquet are zero, so
     B1_market_close is unavailable on F1/F2 and is reported as such.
  2. ET slate_date joins + full Dec-2026 quote_time_log/results.jsonl coverage
     check (15+ ET dates, 23k+ legs); Nov 28-29 excluded. KXNFLTD recorder
     rows=0 -> NFL ATTD F3 15+ date gate fails; supplementary captures cover
     6 ET dates (Dec 10,17,19,20,21,25) and are diagnostic only.
  3. Maker claims require maker_fill_simulator.py on shadow_sim.parquet;
     shadow_sim has 0 NFL rows -> maker sim not estimable, no maker claim.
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
import warnings
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import frozen_evaluator as fe  # noqa: E402

PREFIX = "fbq692_nfl_f3_attd_rb_inside_10_touch_share_vs_qb_rush_vulture"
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
EXP254_DIR = os.path.join(ROOT, "research", "strategy_lab", "exp254_forward")
EXP254_SNAPS = os.path.join(EXP254_DIR, "snaps.jsonl")
EXP254_RESULTS = os.path.join(EXP254_DIR, "results.jsonl")
KALSHI_TD4 = "/workspace/nfl_td_1217/kalshi_td4.json"
QUOTE_LOG_GLOB = os.path.join(ROOT, "research", "model_continuous",
                              "quote_time_log", "log", "*.parquet")
RESULTS_JSONL = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
PARLAY_LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
TMP_PREDS = os.path.join(HERE, "_fbq692_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq692_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq692_tmp_claim.json")

SEED = 6922026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
SPREAD_MAX = 0.05
BAD_MMDD = {"11-28", "11-29"}
SKILL_POS = ["QB", "RB", "WR", "TE", "FB"]
ALIAS = {"LAR": "LA", "JAC": "JAX", "WSH": "WAS", "ARZ": "ARI"}
VULTURE_THRESH = 0.35          # non-RB1 share of inside-5 carries
WEAK_RZ_I5_THRESH = 0.35       # opponent prior i5 rush TD allowed rate threshold
WEAK_RZ_RZ_THRESH = 0.25       # opponent prior RZ rush TD allowed rate threshold

T0 = time.time()


def log(msg):
    print("[fbq692 %6.1fs] %s" % (time.time() - T0, msg), flush=True)


def tn(x):
    return ALIAS.get(str(x), str(x))


def norm_name(x):
    x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower()
    x = re.sub(r"[^a-z ]", " ", x)
    x = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", x)
    return re.sub(r"\s+", " ", x).strip()


def compact_name(x):
    return re.sub(r"[^a-z]", "", norm_name(x))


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
            w = w[w["week"] <= 16].copy()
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
            s = s[s["week"] <= 16].copy()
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


def load_kalshi_dec17(games):
    """Dec 17-21 2026 KXNFLTD 1+ real asks from the Dec-17 capture."""
    out = dict(capture_exists=bool(os.path.exists(KALSHI_TD4)),
               n_markets_1plus=0, n_events=0, n_dst=0)
    if not out["capture_exists"]:
        return pd.DataFrame(columns=["ticker", "event", "player", "nn", "teams",
                                     "yes_bid", "yes_ask", "no_bid", "no_ask",
                                     "is_dst", "game_id", "game_date", "wk",
                                     "source"]), out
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
    teams_all26 = set(games.loc[games.season == 2026, "home_team"]) | \
                  set(games.loc[games.season == 2026, "away_team"])
    def _team_from_ticker(r):
        parts = str(r["ticker"]).split("-")
        code = parts[2] if len(parts) > 2 else ""
        tail = str(r["event"]).split("-")[-1][7:]
        pt = _parse_event_teams_raw(tail, teams_all26)
        if pt is None:
            return None
        p, a, q, b = pt
        if code.startswith(p):
            return a
        if code.startswith(q):
            return b
        if code.startswith(a):
            return a
        if code.startswith(b):
            return b
        return None
    k["team"] = k.apply(_team_from_ticker, axis=1)
    k["teams"] = k.apply(lambda r: [r["team"]] if r["team"] else sorted(r["teams"]), axis=1)
    k["wk"] = 15
    k["source"] = "dec17_capture"
    out.update(n_markets_1plus=int(len(ms)), n_events=int(k["event"].nunique()),
               n_dst=int(k["is_dst"].sum()))
    return k, out


def _parse_event_teams_raw(tail, teams_all):
    for i in range(2, len(tail) - 1):
        p, q = tail[:i], tail[i:]
        a, b = tn(p), tn(q)
        if a in teams_all and b in teams_all:
            return p, a, q, b
    return None


def _match_exp254_code(ev, code, teams_all, name_index):
    tail = ev.split("-")[-1][7:]
    pt = _parse_event_teams_raw(tail, teams_all)
    if pt is None:
        return None, None, None
    p, a, q, b = pt
    if code.startswith(p):
        tm, rest = a, code[len(p):]
    elif code.startswith(q):
        tm, rest = b, code[len(q):]
    elif code.startswith(a):
        tm, rest = a, code[len(a):]
    elif code.startswith(b):
        tm, rest = b, code[len(b):]
    else:
        return None, None, None
    if "DST" in rest:
        return tm, None, "DST"
    m = re.match(r"^([A-Za-z])([A-Za-z'\-]+?)(\d+)$", rest)
    if not m:
        return tm, None, None
    init = m.group(1).lower()
    last = re.sub(r"[^a-z]", "", m.group(2).lower())
    idx = name_index.get(tm, [])
    cand = [x for x in idx if x[2].endswith(last) and x[2].startswith(init)]
    if not cand:
        cand = [x for x in idx if x[2].endswith(last)]
    if not cand:
        return tm, None, None
    cand.sort(key=lambda x: (x[4], x[3]))
    nn, pos, raw = cand[-1][0], cand[-1][1], cand[-1][3]
    return tm, (nn, pos, raw), None


def load_kalshi_exp254(games, weekly):
    """Dec-10 and Dec-25 2026 KXNFLTD 1+ real asks from exp254 forward ledger."""
    out = dict(snaps_rows=0, n_tickers_1plus=0, n_with_results=0,
               n_matched=0, n_unmatched=0, n_dst=0)
    if not os.path.exists(EXP254_SNAPS):
        return pd.DataFrame(), out
    snaps = []
    with open(EXP254_SNAPS) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("strike") != 0.5:
                continue
            snaps.append(r)
    out["snaps_rows"] = int(len(snaps))
    # latest pre-occ snapshot per ticker
    latest = {}
    for r in snaps:
        t = r["ticker"]
        if t not in latest or float(r["hours_to_occ"]) < float(latest[t]["hours_to_occ"]):
            latest[t] = r
    res = {}
    if os.path.exists(EXP254_RESULTS):
        with open(EXP254_RESULTS) as fh:
            for line in fh:
                try:
                    j = json.loads(line)
                except Exception:
                    continue
                if j.get("ticker") and j.get("result") in ("yes", "no"):
                    res[j["ticker"]] = j["result"]
    out["n_with_results"] = int(sum(1 for t in latest if t in res))
    out["n_tickers_1plus"] = int(len(latest))

    w26 = weekly[weekly["season"] == 2026].copy()
    # name index per team: (nn, position, compact, raw, freq)
    idx = {}
    for (tm, nn), g in w26.groupby(["team", "nn"]):
        pos = g["position"].mode().iloc[0] if len(g["position"].mode()) else "NA"
        raw = g["player_display_name"].iloc[0]
        idx.setdefault(tm, []).append((nn, pos, compact_name(nn), raw, len(g)))
    teams_all = set(games.loc[games.season == 2026, "home_team"]) | \
                set(games.loc[games.season == 2026, "away_team"])
    gm = games[games.season == 2026]
    gmap = {}
    for _, r in gm.iterrows():
        gmap[frozenset([r["home_team"], r["away_team"]])] = (r["game_id"], r["gameday"],
                                                            int(r["week"]))
    rows = []
    for ticker, r in latest.items():
        ev = r["event"]
        parts = ticker.split("-")
        code = parts[2] if len(parts) > 2 else ""
        tail = ev.split("-")[-1]
        pt = _parse_event_teams_raw(tail[7:], teams_all)
        if pt is None:
            out["n_unmatched"] += 1
            continue
        p, a, q, b = pt
        tset = {a, b}
        tm, match, err = _match_exp254_code(ev, code, teams_all, idx)
        if err == "DST":
            out["n_dst"] += 1
            continue
        if match is None:
            out["n_unmatched"] += 1
            continue
        nn, pos, raw = match
        gi = gmap.get(frozenset(tset))
        if gi is None:
            out["n_unmatched"] += 1
            continue
        gid, gdate, wk = gi
        no_ask = float(r["no_ask"])
        no_bid = float(r["no_bid"])
        yes_ask = round(1.0 - no_bid, 4)
        yes_bid = round(1.0 - no_ask, 4)
        rows.append(dict(
            ticker=ticker, event=ev, player=raw, nn=nn, teams=[tm], team=tm,
            yes_bid=yes_bid, yes_ask=yes_ask,
            no_bid=round(1.0 - yes_ask, 4), no_ask=round(1.0 - yes_bid, 4),
            is_dst=False, game_id=gid, game_date=gdate, wk=int(wk),
            source="exp254_dec10_25", position=pos,
            results_outcome=(1 if res.get(ticker) == "yes" else 0) if ticker in res else np.nan))
        out["n_matched"] += 1
    out["n_matched_skill"] = int(len(rows))
    return pd.DataFrame(rows), out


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
                w_team_touch=tot["team_car"] + tot["team_tgt"], w_team_tds=tot["team_tds"],
                w_team_i5_rush_td=tot["team_i5_rush_td"], w_team_gl_rush_td=tot["team_i5_rush_td"]))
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
# Feature lists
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
    "is_rb1", "rb1_i5_car_share", "rb1_nonrb1_i5_share", "rb1_vulture_flag",
    "rb1_bellcow_flag", "rb1_qb_i5_share", "rb1_nonrb1_nonqb_i5_share",
    "rb1_weak_rz_flag", "rb1_weak_rz_rz_flag",
    "is_rb1_x_nonrb1_i5_share", "is_rb1_x_bellcow", "is_rb1_x_weak_rz",
    "is_rb1_x_bellcow_x_weak_rz", "is_rb1_x_vulture",
    "is_qb_x_qb_i5_rush_share", "is_qb_x_qb_sneak_share", "is_rb_x_rb2_i5_share",
    "is_rb_x_short_yard_share", "is_rb_x_i5_car_share",
]
CREATIVE_COLS = [
    "c_team_i5_pass_rate", "c_team_rz_pass_rate", "c_off_rz_rush_td_rate",
    "c_off_rz_rec_td_rate", "c_opp_rz_pass_share", "c_snap_x_i5_share",
    "c_is_te_x_rz_tgt_share", "c_is_wr_x_rz_tgt_share", "c_i5_rec_td_pg",
    "c_gl_touch_pg", "c_short_car_pg",
    "c_rb1_i5_share_x_implied", "c_rb1_nonrb1_i5_share_x_spread",
    "c_rb1_bellcow_x_weakrz", "c_rb1_vulture_x_strongrz",
    "c_rb1_td_rate_x_i5share", "c_rb1_team_i5_pass_rate",
    "c_rb1_snap_x_i5share", "c_rb1_car_x_weakrz", "c_rb1_gl_share_x_weakrz",
    "c_rb1_short_share_x_implied", "c_rb1_qb_share_x_short",
    "c_rb1_rb2_share_x_gl", "c_rb1_opp_rz_td_x_i5share",
    "c_rb1_i5_td_rate_x_weakrz",
]
RB1_FEATURES = [
    "car_pg", "tgt_pg", "touch_pg", "td_pg", "snap_pct", "rz_car_pg",
    "i5_car_pg", "i2_car_pg", "gl_car_pg", "short_car_pg",
    "rz_carry_share", "i5_car_share", "gl_carry_share", "short_yard_share",
    "i5_td_rate", "td_share_prior", "td_per_touch", "n_prior_games_log",
    "rb1_i5_car_share", "rb1_nonrb1_i5_share", "rb1_vulture_flag",
    "rb1_bellcow_flag", "rb1_qb_i5_share", "rb1_nonrb1_nonqb_i5_share",
    "rb1_weak_rz_flag", "qb_i5_rush_share", "rb2_i5_share", "qb_sneak_share",
    "def_rz_rush_td_allowed_rate", "def_i5_rush_td_allowed_rate",
    "def_rz_td_allowed_rate", "team_implied_total", "team_spread", "total_line",
    "home_flag", "abs_spread", "dome", "off_td_pg", "off_rz_td_rate",
    "def_td_allowed_pg", "def_rush_td_allowed_pg", "def_rec_td_allowed_pg",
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

    # Placeholders for Kalshi players without a weekly-stat row (DNP / wk16 not yet in stats)
    wk_skill_keys = set(zip(skill.loc[skill["season"] == 2026, "week"].astype(int),
                            skill.loc[skill["season"] == 2026, "nn"],
                            skill.loc[skill["season"] == 2026, "team"]))
    snap26 = snaps[(snaps["season"] == 2026) & (snaps["offense_snaps"].fillna(0) > 0)]
    snap_by = {}
    for _, r in snap26.iterrows():
        snap_by.setdefault((int(r["week"]), r["nn"], r["team"]), r)
    pos_nn = mode_map(weekly, "nn", "position")
    glob_pid = mode_map(weekly, "nn", "player_id")
    gmap = {r["game_id"]: r for _, r in games.iterrows()}
    ph_keys = set()
    ph_rows = []
    for _, kr in kalshi_player.iterrows():
        if bool(kr.get("is_dst", False)):
            continue
        wk = kr.get("wk")
        if pd.isna(wk):
            continue
        wk = int(wk)
        teams = kr.get("teams")
        if not isinstance(teams, (set, list, tuple)):
            teams = [kr.get("team")]
        teams = [t for t in teams if t]
        teams = sorted(teams)
        for t in teams:
            if (wk, kr["nn"], t) in wk_skill_keys or (wk, kr["nn"], t) in ph_keys:
                continue
            sr = snap_by.get((wk, kr["nn"], t))
            pos = sr["position"] if sr is not None else pos_nn.get(kr["nn"], None)
            if pos not in SKILL_POS:
                continue
            gid = kr.get("game_id")
            gr = gmap.get(gid)
            if gr is None:
                continue
            pid = glob_pid.get(kr["nn"], "ext2026:" + kr["nn"])
            hf = 1.0 if t == gr["home_team"] else 0.0
            spv = pd.to_numeric(pd.Series([gr["spread_line"]]), errors="coerce").iloc[0]
            tlv = pd.to_numeric(pd.Series([gr["total_line"]]), errors="coerce").iloc[0]
            opp = gr["away_team"] if hf == 1 else gr["home_team"]
            tspread = spv if hf == 1 else -spv
            row = dict(season=2026, week=wk, season_type="REG", game_id=gid, team=t,
                       opponent_team=opp, player_id=pid,
                       player_display_name=kr.get("player", kr["nn"]), position=pos,
                       carries=0.0, targets=0.0, receptions=0.0, rushing_tds=0.0,
                       receiving_tds=0.0, nn=kr["nn"], y_td=0, td_cnt=0.0,
                       home_team=gr["home_team"], away_team=gr["away_team"],
                       gameday=gr["gameday"], spread_line=spv, total_line=tlv,
                       home_flag=hf, team_spread=tspread,
                       team_implied_total=(tlv + tspread) / 2.0 if pd.notna(tlv) and pd.notna(tspread) else np.nan,
                       abs_spread=abs(spv) if pd.notna(spv) else np.nan,
                       dome=gr["dome"], game_date=gr["gameday"], is_placeholder=1,
                       offense_pct=(sr["offense_pct"] if sr is not None else np.nan))
            for c in pbp_cnt:
                row[c] = 0.0
            ph_rows.append(row)
            ph_keys.add((wk, kr["nn"], t))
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
                 "team_short_car", "team_i5_rush_td", "team_i2_rush_td",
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
                "w_team_tds", "w_team_i5_rush_td"]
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

    # ---------- RB1 identification by strictly prior inside-5 carries ----------
    pw["rb_rank"] = np.nan
    rbs = pw.loc[pw["position"] == "RB"]
    if len(rbs):
        rs = rbs.sort_values(["season", "week", "team", "w_i5_car", "w_car", "w_tgt"],
                             ascending=[True, True, True, False, False, False]).copy()
        rs["rb_rank"] = rs.groupby(["season", "week", "team"]).cumcount() + 1
        pw.loc[rs.index, "rb_rank"] = rs["rb_rank"]
    pw["is_rb1"] = (pd.to_numeric(pw["rb_rank"], errors="coerce") == 1).astype(float)
    pw["is_rb2"] = (pd.to_numeric(pw["rb_rank"], errors="coerce") == 2).astype(float)
    rb1_rows = pw[pw["is_rb1"] == 1][["season", "week", "team",
                                        "w_i5_car", "w_car", "w_gl_car", "w_short_car",
                                        "w_i5_rush_td", "w_rush_td", "w_rec_td", "w_i5_tgt"]].copy()
    rb1_map = rb1_rows.groupby(["season", "week", "team"], as_index=False).agg(
        rb1_w_i5_car=("w_i5_car", "sum"), rb1_w_car=("w_car", "sum"),
        rb1_w_gl_car=("w_gl_car", "sum"), rb1_w_short_car=("w_short_car", "sum"),
        rb1_w_i5_rush_td=("w_i5_rush_td", "sum"), rb1_w_rush_td=("w_rush_td", "sum"),
        rb1_w_rec_td=("w_rec_td", "sum"), rb1_w_i5_tgt=("w_i5_tgt", "sum"))
    pw = pw.merge(rb1_map, on=["season", "week", "team"], how="left")
    wteam_i5 = pd.to_numeric(pw["w_team_i5_car"], errors="coerce").fillna(0.0).values
    rb1_i5 = pd.to_numeric(pw["rb1_w_i5_car"], errors="coerce").fillna(0.0).values
    with np.errstate(divide="ignore", invalid="ignore"):
        rb1_share = np.where(wteam_i5 > 0, np.clip(rb1_i5 / np.maximum(wteam_i5, 1e-6), 0.0, 1.0), np.nan)
    pw["rb1_i5_car_share"] = rb1_share
    pw["rb1_nonrb1_i5_share"] = np.where(np.isfinite(rb1_share), np.clip(1.0 - rb1_share, 0.0, 1.0), np.nan)
    nonrb1 = pd.to_numeric(pw["rb1_nonrb1_i5_share"], errors="coerce")
    pw["rb1_vulture_flag"] = (nonrb1 >= VULTURE_THRESH).fillna(False).astype(float)
    pw["rb1_bellcow_flag"] = (nonrb1 < VULTURE_THRESH).fillna(False).astype(float)
    pw["rb1_qb_i5_share"] = pd.to_numeric(pw["qb_i5_rush_share"], errors="coerce")
    pw["rb1_nonrb1_nonqb_i5_share"] = np.clip(
        (pd.to_numeric(pw["rb1_nonrb1_i5_share"], errors="coerce").fillna(0.0)
         - pd.to_numeric(pw["rb1_qb_i5_share"], errors="coerce").fillna(0.0)).values, 0.0, 1.0)
    def_i5 = pd.to_numeric(pw["def_i5_rush_td_allowed_rate"], errors="coerce")
    def_rz = pd.to_numeric(pw["def_rz_rush_td_allowed_rate"], errors="coerce")
    pw["rb1_weak_rz_flag"] = (def_i5 >= WEAK_RZ_I5_THRESH).fillna(False).astype(float)
    pw["rb1_weak_rz_rz_flag"] = (def_rz >= WEAK_RZ_RZ_THRESH).fillna(False).astype(float)
    pw["is_rb1_x_nonrb1_i5_share"] = pw["is_rb1"] * pw["rb1_nonrb1_i5_share"].fillna(0.0)
    pw["is_rb1_x_bellcow"] = pw["is_rb1"] * pw["rb1_bellcow_flag"]
    pw["is_rb1_x_weak_rz"] = pw["is_rb1"] * pw["rb1_weak_rz_flag"]
    pw["is_rb1_x_bellcow_x_weak_rz"] = pw["is_rb1"] * pw["rb1_bellcow_flag"] * pw["rb1_weak_rz_flag"]
    pw["is_rb1_x_vulture"] = pw["is_rb1"] * pw["rb1_vulture_flag"]
    pw["is_qb_x_qb_i5_rush_share"] = pw["is_qb"] * pw["qb_i5_rush_share"]
    pw["is_qb_x_qb_sneak_share"] = pw["is_qb"] * pw["qb_sneak_share"]
    pw["is_rb_x_rb2_i5_share"] = pw["is_rb"] * pw["rb2_i5_share"]
    pw["is_rb_x_short_yard_share"] = pw["is_rb"] * pw["short_yard_share"]
    pw["is_rb_x_i5_car_share"] = pw["is_rb"] * pw["i5_car_share"]

    # ---------- creative t2735u candidates ----------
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
    pw["c_rb1_i5_share_x_implied"] = pw["is_rb1"] * pw["rb1_i5_car_share"].fillna(0.0) * pw["team_implied_total"].fillna(0.0)
    pw["c_rb1_nonrb1_i5_share_x_spread"] = pw["is_rb1"] * pw["rb1_nonrb1_i5_share"].fillna(0.0) * pw["team_spread"].fillna(0.0)
    pw["c_rb1_bellcow_x_weakrz"] = pw["is_rb1"] * pw["rb1_bellcow_flag"] * pw["rb1_weak_rz_flag"]
    pw["c_rb1_vulture_x_strongrz"] = pw["is_rb1"] * pw["rb1_vulture_flag"] * (1.0 - pw["rb1_weak_rz_flag"])
    pw["c_rb1_td_rate_x_i5share"] = pw["is_rb1"] * pw["i5_td_rate"].fillna(0.0) * pw["rb1_i5_car_share"].fillna(0.0)
    pw["c_rb1_team_i5_pass_rate"] = pw["is_rb1"] * pw["p_team_i5_pass_rate"].fillna(0.0)
    pw["c_rb1_snap_x_i5share"] = pw["is_rb1"] * pw["snap_pct"].fillna(0.0) * pw["rb1_i5_car_share"].fillna(0.0)
    pw["c_rb1_car_x_weakrz"] = pw["is_rb1"] * pw["car_pg"].fillna(0.0) * pw["rb1_weak_rz_flag"]
    pw["c_rb1_gl_share_x_weakrz"] = pw["is_rb1"] * pw["gl_carry_share"].fillna(0.0) * pw["rb1_weak_rz_flag"]
    pw["c_rb1_short_share_x_implied"] = pw["is_rb1"] * pw["short_yard_share"].fillna(0.0) * pw["team_implied_total"].fillna(0.0)
    pw["c_rb1_qb_share_x_short"] = pw["is_rb1"] * pw["qb_i5_rush_share"].fillna(0.0) * pw["short_yard_share"].fillna(0.0)
    pw["c_rb1_rb2_share_x_gl"] = pw["is_rb1"] * pw["rb2_i5_share"].fillna(0.0) * pw["gl_carry_share"].fillna(0.0)
    pw["c_rb1_opp_rz_td_x_i5share"] = pw["is_rb1"] * pw["def_rz_td_allowed_rate"].fillna(0.0) * pw["rb1_i5_car_share"].fillna(0.0)
    pw["c_rb1_i5_td_rate_x_weakrz"] = pw["is_rb1"] * pw["i5_td_rate"].fillna(0.0) * pw["rb1_weak_rz_flag"]

    pw = pw.replace([np.inf, -np.inf], np.nan)
    return pw, twp, ph_keys


# ---------------------------------------------------------------------------
# Model: Stage-1 team TD Poisson + Stage-2 player TD Poisson + Platt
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
              l2_team=1.0, l2_player=2.0, player_subset=None):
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
    if player_subset is not None:
        ptr = ptr[ptr[player_subset] == 1].copy()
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


def cluster_boot_diff(clusters, y, maskA, maskB, B=B_BOOT, seed=SEED):
    """Cluster bootstrap difference mean(y[A]) - mean(y[B])."""
    y = np.asarray(y, float)
    A = np.asarray(maskA, bool).astype(float)
    Bm = np.asarray(maskB, bool).astype(float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    if C < 2:
        return None
    cA = np.bincount(codes, weights=y * A, minlength=C)
    nA = np.bincount(codes, weights=A, minlength=C)
    cB = np.bincount(codes, weights=y * Bm, minlength=C)
    nB = np.bincount(codes, weights=Bm, minlength=C)
    est = float(y[A > 0].mean() - y[Bm > 0].mean()) if (A.sum() > 0 and Bm.sum() > 0) else float("nan")
    rng = np.random.default_rng(seed)
    mat = rng.integers(0, C, size=(B, C))
    sA = cA[mat].sum(axis=1)
    dA = nA[mat].sum(axis=1)
    sB = cB[mat].sum(axis=1)
    dB = nB[mat].sum(axis=1)
    ok = (dA > 0) & (dB > 0)
    draws = sA[ok] / dA[ok] - sB[ok] / dB[ok]
    if len(draws) < 2:
        return None
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_ge0 = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(estimate=est, ci95=[float(lo), float(hi)],
                p_le0=float(p_le0), p_ge0=float(p_ge0), draws_mean=float(np.mean(draws)))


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


def market_metrics(df, p_model_col, p_market_col, y_col="y_td", clusters_col="game_id", seed=SEED):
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
    q = p[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.clip(q, 0.0, 1.0)
    return out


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
        out.update(nfl_markets=nfl_m, atttd_rows=td_rows, available=bool(td_rows > 0))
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
        try:
            cs = mod.cell_stats(sdf, "L_bid", "fill_bid", B=2000, seed=SEED)
            if cs:
                pt = cs.get("point", {})
                cg = cs.get("ci_gid", {})
                out["full_shadow_diagnostic"] = dict(
                    n=pt.get("n"), n_dates=pt.get("n_dates"),
                    fill_rate=pt.get("fill_rate"), y_fill=pt.get("y_fill"),
                    adverse_vs_all=pt.get("adverse_vs_all"),
                    roi_fill_ceil=pt.get("roi_fill_ceil"),
                    ci_gid_roi_fill_ceil=cg.get("roi_fill_ceil"),
                    ci_gid_adverse_vs_all=cg.get("adverse_vs_all"),
                    note="diagnostic only; zero NFL rows so not applicable to FBQ-692")
        except Exception as e2:
            out["cell_stats_error"] = str(e2)
        out["note"] = ("shadow_sim contains no NFL/KXNFLTD rows (NCAAB/NBA/NHL only); "
                       "fill-conditional maker sim and |Delta_AS| are not estimable. "
                       "No maker ROI claim is made.")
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
               "--study-id", "FBQ692", "--variant-id", variant,
               "--family", "fbq692_nfl_attd_rb1_vulture", "--status", "discard",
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
    if isinstance(o, (set, frozenset)):
        return sorted(str(x) for x in o)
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
# 2020-2026 outcome-only RB1 panel (weekly stats only; no PBP pre-2023)
# ---------------------------------------------------------------------------
def outcome_only_panel():
    from collections import defaultdict
    frames = []
    for y in range(2020, 2027):
        w = pd.read_csv(WEEK_TMPL.format(y), low_memory=False,
                        usecols=["season", "week", "season_type", "team", "player_id",
                                 "player_display_name", "position", "carries", "targets",
                                 "rushing_tds", "receiving_tds"])
        w = w[(w.season_type == "REG") & (w.season == y) &
              (w["position"].isin(SKILL_POS))].copy()
        w["team"] = w["team"].map(tn)
        w["player_id"] = w["player_id"].astype(str)
        w["nn"] = w["player_display_name"].map(norm_name)
        for c in ["carries", "targets", "rushing_tds", "receiving_tds"]:
            w[c] = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
        w["y_td"] = ((w["rushing_tds"] + w["receiving_tds"]) >= 1).astype(int)
        frames.append(w)
    w = pd.concat(frames, ignore_index=True)
    w = w.sort_values(["player_id", "season", "week"]).reset_index(drop=True)
    state = defaultdict(dict)
    wcar = np.zeros(len(w))
    wtgt = np.zeros(len(w))
    for i, r in w.iterrows():
        pid = r["player_id"]
        S = int(r["season"])
        st = state[pid]
        tot_c = 0.0
        tot_t = 0.0
        for s, d in st.items():
            ww = 1.0 if s == S else 0.5 ** (S - s)
            tot_c += ww * d["car"]
            tot_t += ww * d["tgt"]
        wcar[i] = tot_c
        wtgt[i] = tot_t
        d = st.setdefault(S, {"car": 0.0, "tgt": 0.0})
        d["car"] += float(r["carries"])
        d["tgt"] += float(r["targets"])
    w["w_car"] = wcar
    w["w_tgt"] = wtgt
    w["rb_rank"] = np.nan
    rb = w[w["position"] == "RB"].sort_values(
        ["season", "week", "team", "w_car", "w_tgt"],
        ascending=[True, True, True, False, False]).copy()
    rb["rb_rank"] = rb.groupby(["season", "week", "team"]).cumcount() + 1
    w.loc[rb.index, "rb_rank"] = rb["rb_rank"]
    w["is_rb1"] = (w["rb_rank"] == 1)
    out = {}
    for y in range(2020, 2027):
        wy = w[w["season"] == y]
        r1 = wy[wy["is_rb1"]]
        out[str(y)] = dict(
            n=int(len(wy)), hit_rate=float(wy["y_td"].mean()),
            n_rb1=int(len(r1)), rb1_hit_rate=float(r1["y_td"].mean()) if len(r1) else None,
            qb_hit_rate=float(wy.loc[wy["position"] == "QB", "y_td"].mean()) if (wy["position"] == "QB").any() else None,
            non_rb1_hit_rate=float(wy.loc[~wy["is_rb1"], "y_td"].mean()) if (~wy["is_rb1"]).any() else None)
    return out


def subset_stats(df, mask):
    sub = df[mask]
    if len(sub) == 0:
        return dict(n=0)
    y = sub["y_td"].values.astype(float)
    p = sub["p_model"].values.astype(float)
    return dict(n=int(len(sub)), n_games=int(sub["game_id"].nunique()),
                hit_rate=float(y.mean()), mean_pred=float(p.mean()),
                brier=float(brier(p, y)))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    for p in (OUT_JSON, OUT_MD):
        if os.path.exists(p) and git_tracked(p):
            raise RuntimeError("refusing to overwrite git-tracked report: %s" % p)
    log("loading games / weekly / snaps / kalshi captures ...")
    games = load_games()
    weekly = load_weekly(games)
    snaps = load_snaps(weekly)
    k_dec17, dec17_info = load_kalshi_dec17(games)
    k_exp, exp_info = load_kalshi_exp254(games, weekly)
    kalshi_all = pd.concat([k_dec17, k_exp], ignore_index=True)
    kalshi_players = kalshi_all[~kalshi_all["is_dst"].fillna(False).astype(bool)].copy()
    pos_map = mode_map(weekly, "player_id", "position")
    log("loading PBP 2023-2026 ...")
    player_pbp, team_pbp = load_pbp_all(pos_map)
    log("building strictly lagged features ...")
    pw, tw, ph_keys = build_features(weekly, games, snaps, pos_map,
                                     player_pbp, team_pbp, kalshi_players)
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

    # ---------- F1: 2023 -> 2024, F2: 2023-2024 -> 2025 ----------
    fold_preds = {}
    for fold, tr_seasons, te_season in (("F1", {2023}, 2024),
                                        ("F2", {2023, 2024}, 2025)):
        log("fit %s ..." % fold)
        mp = fit_model(pw, tw, mask_player_seasons(tr_seasons),
                       mask_team_seasons(tr_seasons), PRIMARY_FEATURES)
        mr = fit_model(pw, tw, mask_player_seasons(tr_seasons),
                       mask_team_seasons(tr_seasons), RB1_FEATURES, player_subset="is_rb1")
        test = pw[(pw["season"] == te_season) & (pw["is_placeholder"] == 0) &
                  (pw["w_games"] > 0.05)].copy()
        pred = predict_model(mp, test)
        pred_r = predict_model(mr, test)
        pred["p_model_rb1"] = pred_r["p_model"].values
        tr = pw[mask_player_seasons(tr_seasons) & (pw["w_games"] > 0.05) &
                (pw["is_placeholder"] == 0)]
        base = float(tr["y_td"].mean())
        base_rb1 = float(tr.loc[tr["is_rb1"] == 1, "y_td"].mean())
        res = fold_metrics(pred, "p_model", "y_td", p_base=base)
        val = (pred["y_td"].values - base) ** 2 - (pred["y_td"].values - pred["p_model"].values) ** 2
        fb = boot_both(pred, val, seed=SEED + (1 if fold == "F1" else 2))
        res["delta_brier_vs_base_ci95_date"] = fb["ci_date"]
        res["p_delta_brier_vs_base_date"] = fb["p_date"]
        rb1_df = pred[pred["is_rb1"] == 1].copy()
        rb1_df["p_model"] = rb1_df["p_model_rb1"].values
        res_rb1 = fold_metrics(rb1_df, "p_model", "y_td", p_base=base_rb1)
        val_r = (rb1_df["y_td"].values - base_rb1) ** 2 - (rb1_df["y_td"].values - rb1_df["p_model"].values) ** 2
        frb = boot_both(rb1_df, val_r, seed=SEED + (3 if fold == "F1" else 4))
        res_rb1["delta_brier_vs_base_ci95_date"] = frb["ci_date"]
        res_rb1["p_delta_brier_vs_base_date"] = frb["p_date"]
        # mechanism: vulture vs bellcow RB1 hit rate; bellcow weakRZ vs strongRZ
        y = rb1_df["y_td"].values.astype(float)
        vmask = rb1_df["rb1_vulture_flag"].values == 1
        bmask = rb1_df["rb1_bellcow_flag"].values == 1
        wmask = (rb1_df["rb1_weak_rz_flag"].values == 1) & bmask
        smask = (rb1_df["rb1_weak_rz_flag"].values == 0) & bmask
        dv = cluster_boot_diff(rb1_df["game_id"].values, y, vmask, bmask,
                               seed=SEED + (5 if fold == "F1" else 6)) or {}
        dw = cluster_boot_diff(rb1_df["game_id"].values, y, wmask, smask,
                               seed=SEED + (7 if fold == "F1" else 8)) or {}
        fold_preds[fold] = dict(
            pred=pred, pred_rb1=rb1_df, base=base, base_rb1=base_rb1,
            res_primary=res, res_rb1=res_rb1, mech_vult_vs_bell=dv,
            mech_weakrz_vs_strongrz=dw,
            subsets=dict(
                rb1_all=subset_stats(rb1_df, np.ones(len(rb1_df), bool)),
                rb1_vulture=subset_stats(rb1_df, vmask),
                rb1_bellcow=subset_stats(rb1_df, bmask),
                rb1_bellcow_weakrz=subset_stats(rb1_df, wmask),
                rb1_vulture_strongrz=subset_stats(rb1_df, (rb1_df["rb1_vulture_flag"].values == 1) & (rb1_df["rb1_weak_rz_flag"].values == 0)),
                qb=subset_stats(pred, pred["position"].values == "QB"),
            ))

    # ---------- F3: 2026 weeks 14/15/16 KXNFLTD real asks ----------
    log("fit F3 week models (2026 wk14/15/16) ...")
    week_preds = {}
    week_bases = {}
    for wk in (14, 15, 16):
        mp = fit_model(pw, tw, mask_player_upto({2023, 2024, 2025}, wk),
                       mask_team_upto({2023, 2024, 2025}, wk), PRIMARY_FEATURES)
        mr = fit_model(pw, tw, mask_player_upto({2023, 2024, 2025}, wk),
                       mask_team_upto({2023, 2024, 2025}, wk), RB1_FEATURES,
                       player_subset="is_rb1")
        rows_wk = pw[(pw["season"] == 2026) & (pw["week"] == wk)].copy()
        pwk = predict_model(mp, rows_wk)
        prwk = predict_model(mr, rows_wk)
        pwk["p_model_rb1"] = prwk["p_model"].values
        wmap = {}
        for _, r in pwk.iterrows():
            wmap[(wk, r["nn"], r["team"])] = r
        week_preds[wk] = wmap
        trm = pw[mask_player_upto({2023, 2024, 2025}, wk) & (pw["w_games"] > 0.05) &
                 (pw["is_placeholder"] == 0)]
        week_bases[wk] = float(trm["y_td"].mean())

    kf_rows = []
    n_unres = 0
    n_non_skill = 0
    for _, r in k_dec17.iterrows():
        if bool(r["is_dst"]):
            continue
        prow = None
        tm = r.get("team")
        cand_teams = [tm] if tm else sorted(r["teams"])
        for t in cand_teams:
            k = (15, r["nn"], t)
            if k in week_preds[15]:
                prow = week_preds[15][k]
                tm = t
                break
        if prow is None:
            n_unres += 1
            continue
        if prow["position"] not in SKILL_POS:
            n_non_skill += 1
            continue
        kf_rows.append(dict(
            ticker=r["ticker"], event=r["event"], source="dec17_capture",
            player=r["player"], team=tm, opponent=prow["opponent_team"],
            position=prow["position"], wk=15,
            game_id=(r["game_id"] if pd.notna(r["game_id"]) else prow["game_id"]),
            game_date=(str(r["game_date"]) if pd.notna(r["game_date"]) else str(prow["game_date"])),
            yes_bid=float(r["yes_bid"]), yes_ask=float(r["yes_ask"]),
            no_bid=float(r["no_bid"]), no_ask=float(r["no_ask"]),
            p_model=float(prow["p_model"]), p_model_rb1=float(prow["p_model_rb1"]),
            y=int(prow["y_td"]), matched_kind=("stats" if prow["is_placeholder"] == 0 else "snap_only"),
            is_rb1=float(prow["is_rb1"]),
            rb1_nonrb1_i5_share=float(prow["rb1_nonrb1_i5_share"]) if pd.notna(prow["rb1_nonrb1_i5_share"]) else np.nan,
            rb1_vulture_flag=float(prow["rb1_vulture_flag"]),
            rb1_bellcow_flag=float(prow["rb1_bellcow_flag"]),
            rb1_weak_rz_flag=float(prow["rb1_weak_rz_flag"]),
            def_i5_rush_td_allowed_rate=float(prow["def_i5_rush_td_allowed_rate"]) if pd.notna(prow["def_i5_rush_td_allowed_rate"]) else np.nan,
            base_p=week_bases[15]))
    for _, r in k_exp.iterrows():
        if bool(r["is_dst"]):
            continue
        wk = int(r["wk"])
        tm = r["team"]
        prow = week_preds.get(wk, {}).get((wk, r["nn"], tm))
        if prow is None:
            n_unres += 1
            continue
        if prow["position"] not in SKILL_POS:
            n_non_skill += 1
            continue
        if pd.notna(r.get("results_outcome", np.nan)):
            y = int(r["results_outcome"])
            mk = "results"
        elif prow["is_placeholder"] == 0:
            y = int(prow["y_td"])
            mk = "stats"
        else:
            n_unres += 1
            continue
        kf_rows.append(dict(
            ticker=r["ticker"], event=r["event"], source="exp254_dec10_25",
            player=r["player"], team=tm, opponent=prow["opponent_team"],
            position=prow["position"], wk=wk,
            game_id=r["game_id"], game_date=str(r["game_date"]),
            yes_bid=float(r["yes_bid"]), yes_ask=float(r["yes_ask"]),
            no_bid=float(r["no_bid"]), no_ask=float(r["no_ask"]),
            p_model=float(prow["p_model"]), p_model_rb1=float(prow["p_model_rb1"]),
            y=y, matched_kind=mk,
            is_rb1=float(prow["is_rb1"]),
            rb1_nonrb1_i5_share=float(prow["rb1_nonrb1_i5_share"]) if pd.notna(prow["rb1_nonrb1_i5_share"]) else np.nan,
            rb1_vulture_flag=float(prow["rb1_vulture_flag"]),
            rb1_bellcow_flag=float(prow["rb1_bellcow_flag"]),
            rb1_weak_rz_flag=float(prow["rb1_weak_rz_flag"]),
            def_i5_rush_td_allowed_rate=float(prow["def_i5_rush_td_allowed_rate"]) if pd.notna(prow["def_i5_rush_td_allowed_rate"]) else np.nan,
            base_p=week_bases.get(wk, 0.16)))
    kf_all = pd.DataFrame(kf_rows)
    if len(kf_all):
        kf_all["p_mid"] = (kf_all["yes_bid"] + kf_all["yes_ask"]) / 2.0
        kf_all["p_ask"] = kf_all["yes_ask"]
        kf_all["fee_yes"] = kalshi_taker_fee(kf_all["yes_ask"].values)
        kf_all["fee_no"] = kalshi_taker_fee(kf_all["no_ask"].values)
        kf_all["spread"] = kf_all["yes_ask"] - kf_all["yes_bid"]
        kf_all["spread_ok"] = (kf_all["spread"] >= -1e-9) & (kf_all["spread"] <= SPREAD_MAX + 1e-6)
        kf_all["price_ok"] = ((kf_all["yes_ask"] > 0) & (kf_all["yes_ask"] < 1) &
                              (kf_all["yes_bid"] >= 0) & (kf_all["yes_bid"] < 1) &
                              (kf_all["no_ask"] > 0) & (kf_all["no_ask"] <= 1) &
                              (kf_all["no_bid"] >= 0) & (kf_all["no_bid"] < 1))
        kf_valid = kf_all[kf_all["spread_ok"] & kf_all["price_ok"]].copy()
        kf_valid = kf_valid[~kf_valid["game_date"].astype(str).str[5:10].isin(list(BAD_MMDD))].copy()
    else:
        kf_valid = kf_all.copy()
    log("F3 panel rows=%d valid=%d dates=%d unmatched=%d non_skill=%d" % (
        len(kf_all), len(kf_valid),
        int(kf_valid["game_date"].nunique()) if len(kf_valid) else 0, n_unres, n_non_skill))

    base_f3 = float(pw[mask_player_upto({2023, 2024, 2025}, 16) & (pw["w_games"] > 0.05) &
                       (pw["is_placeholder"] == 0)]["y_td"].mean())
    f3_ask = market_metrics(kf_valid, "p_model", "p_ask", "y", clusters_col="game_id")
    f3_mid = market_metrics(kf_valid, "p_model", "p_mid", "y", clusters_col="game_id")
    for label, mm in (("ask", f3_ask), ("mid", f3_mid)):
        pcol = "p_ask" if label == "ask" else "p_mid"
        val_b = (kf_valid["y"].values - kf_valid[pcol].values) ** 2 - \
                (kf_valid["y"].values - kf_valid["p_model"].values) ** 2
        bb = boot_both(kf_valid, val_b, seed=SEED + (30 if label == "ask" else 35))
        mm["delta_brier_vs_%s" % label] = bb["estimate"]
        mm["delta_brier_vs_%s_ci95" % label] = bb["ci_gid"]
        mm["delta_brier_vs_%s_ci95_date" % label] = bb["ci_date"]
        mm["p_delta_brier_vs_%s_le0" % label] = bb["p_gid"]
        mm["p_delta_brier_vs_%s_le0_date" % label] = bb["p_date"]
        val_l = -(kf_valid["y"].values * np.log(np.clip(kf_valid[pcol].values, 1e-6, 1 - 1e-6)) +
                  (1 - kf_valid["y"].values) * np.log(1 - np.clip(kf_valid[pcol].values, 1e-6, 1 - 1e-6))) + \
                (kf_valid["y"].values * np.log(np.clip(kf_valid["p_model"].values, 1e-6, 1 - 1e-6)) +
                 (1 - kf_valid["y"].values) * np.log(1 - np.clip(kf_valid["p_model"].values, 1e-6, 1 - 1e-6)))
        lb = boot_both(kf_valid, val_l, seed=SEED + (31 if label == "ask" else 36))
        mm["delta_logloss_vs_%s" % label] = lb["estimate"]
        mm["delta_logloss_vs_%s_ci95" % label] = lb["ci_gid"]
        mm["delta_logloss_vs_%s_ci95_date" % label] = lb["ci_date"]
        mm["p_delta_logloss_vs_%s_le0" % label] = lb["p_gid"]
        mm["p_delta_logloss_vs_%s_le0_date" % label] = lb["p_date"]
        mm["n_dates"] = int(kf_valid["game_date"].nunique())
        mm["brier_market"] = float(brier(kf_valid[pcol].values, kf_valid["y"].values))
        mm["log_loss_market"] = float(logloss(kf_valid[pcol].values, kf_valid["y"].values))

    def band_eval(sub, band_name, side="yes"):
        if len(sub) == 0:
            return dict(band=band_name, side=side, n=0)
        if side == "yes":
            ask = sub["yes_ask"].values.astype(float)
            fee = sub["fee_yes"].values.astype(float)
            hit = sub["y"].values.astype(float)
        else:
            ask = sub["no_ask"].values.astype(float)
            fee = sub["fee_no"].values.astype(float)
            hit = 1.0 - sub["y"].values.astype(float)
        cost = ask + fee
        edge = hit - cost
        roi = edge / cost
        eb = boot_both(sub, edge, seed=SEED + 10 + len(sub) % 31)
        rb = boot_both(sub, roi, seed=SEED + 20 + len(sub) % 31)
        return dict(band=band_name, side=side, n=int(len(sub)),
                    n_games=int(sub["game_id"].nunique()),
                    n_dates=int(sub["game_date"].nunique()),
                    hit_rate=float(hit.mean()), mean_ask=float(ask.mean()),
                    mean_ask_plus_fee=float(cost.mean()),
                    edge_hit_minus_cost=eb["estimate"], edge_ci95=eb["ci_gid"],
                    edge_ci95_date=eb["ci_date"], p_edge_le0=eb["p_gid"],
                    p_edge_le0_date=eb["p_date"], roi_post_fee=rb["estimate"],
                    roi_post_fee_ci95=rb["ci_gid"],
                    roi_post_fee_ci95_date=rb["ci_date"],
                    p_roi_le0=rb["p_gid"], p_roi_le0_date=rb["p_date"],
                    fe_roi_post_fee=fe_eval(sub, hit, ask, sub["p_model"].values, sub["game_date"], sub["game_id"]).get("roi_post_fee") if side == "yes" else None)

    rb1_f3 = kf_valid[kf_valid["is_rb1"] == 1].copy() if len(kf_valid) else kf_valid
    bands = dict(
        target_rb1_vulture_no_83_95=band_eval(
            rb1_f3[(rb1_f3["rb1_vulture_flag"] == 1) & (rb1_f3["no_ask"] >= 0.83) & (rb1_f3["no_ask"] <= 0.95)],
            "RB1_VULTURE_NO_83_95", "no") if len(rb1_f3) else dict(n=0),
        target_rb1_bellcow_weakrz_yes_35_65=band_eval(
            rb1_f3[(rb1_f3["rb1_bellcow_flag"] == 1) & (rb1_f3["rb1_weak_rz_flag"] == 1) &
                   (rb1_f3["yes_ask"] >= 0.35) & (rb1_f3["yes_ask"] <= 0.65)],
            "RB1_BELLCOW_WEAKRZ_YES_35_65", "yes") if len(rb1_f3) else dict(n=0),
        rb1_yes_35_65=band_eval(
            rb1_f3[(rb1_f3["yes_ask"] >= 0.35) & (rb1_f3["yes_ask"] <= 0.65)],
            "RB1_YES_35_65", "yes") if len(rb1_f3) else dict(n=0),
        rb1_no_83_95=band_eval(
            rb1_f3[(rb1_f3["no_ask"] >= 0.83) & (rb1_f3["no_ask"] <= 0.95)],
            "RB1_NO_83_95", "no") if len(rb1_f3) else dict(n=0),
        rb1_bellcow_yes_35_65=band_eval(
            rb1_f3[(rb1_f3["rb1_bellcow_flag"] == 1) &
                   (rb1_f3["yes_ask"] >= 0.35) & (rb1_f3["yes_ask"] <= 0.65)],
            "RB1_BELLCOW_YES_35_65", "yes") if len(rb1_f3) else dict(n=0),
        rb1_vulture_yes_35_65=band_eval(
            rb1_f3[(rb1_f3["rb1_vulture_flag"] == 1) &
                   (rb1_f3["yes_ask"] >= 0.35) & (rb1_f3["yes_ask"] <= 0.65)],
            "RB1_VULTURE_YES_35_65", "yes") if len(rb1_f3) else dict(n=0),
        all_valid_yes=band_eval(kf_valid, "ALL_VALID_YES", "yes"),
        no_ceiling=band_eval(kf_valid[kf_valid["no_ask"] >= 0.80], "NO_ASK_GE_0.80", "no") if len(kf_valid) else dict(n=0),
        model_selected_yes=band_eval(
            kf_valid[kf_valid["p_model"] >= kf_valid["yes_ask"] + kf_valid["fee_yes"]],
            "MODEL_SELECTED_YES", "yes") if len(kf_valid) else dict(n=0),
    )
    band_yes_35 = bands["target_rb1_bellcow_weakrz_yes_35_65"]
    band_no = bands["target_rb1_vulture_no_83_95"]
    log("F3 metrics: n=%d dates=%d target_no_n=%s target_yes_n=%s" % (
        len(kf_valid), int(kf_valid["game_date"].nunique()) if len(kf_valid) else 0,
        band_no.get("n"), band_yes_35.get("n")))

    # ---------- ablations on F1+F2 ----------
    log("ablations ...")
    pred_f1 = fold_preds["F1"]["pred"]
    pred_f2 = fold_preds["F2"]["pred"]
    test_f1 = pw[(pw["season"] == 2024) & (pw["is_placeholder"] == 0) & (pw["w_games"] > 0.05)].copy()
    test_f2 = pw[(pw["season"] == 2025) & (pw["is_placeholder"] == 0) & (pw["w_games"] > 0.05)].copy()
    m1_nv = fit_model(pw, tw, mask_player_seasons({2023}), mask_team_seasons({2023}), CORE_FEATURES)
    p1_nv = predict_model(m1_nv, test_f1)
    m2_nv = fit_model(pw, tw, mask_player_seasons({2023, 2024}),
                      mask_team_seasons({2023, 2024}), CORE_FEATURES)
    p2_nv = predict_model(m2_nv, test_f2)
    m1_cr = fit_model(pw, tw, mask_player_seasons({2023}), mask_team_seasons({2023}), CREATIVE_MODEL_FEATURES)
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
                    brier_primary=float(brier(pprim, y)), brier_alt=float(brier(palt, y)),
                    delta_brier_benefit=float(np.mean(val)), ci95=[lo, hi],
                    ci95_date=[ld, hd], p_le0=pv, p_le0_date=pd_)

    vulture_ablation = ablation_block(p1_nv, p2_nv, "no_vulture_vs_primary", False)
    creative_ablation = ablation_block(p1_cr, p2_cr, "primary_plus_creative_vs_primary", True)

    log("univariate creative candidates ...")
    cand = univariate_wf(pw, [("F1", {2023}, 2024), ("F2", {2023, 2024}, 2025)], CREATIVE_COLS)
    cand_hits = sum(1 for c in cand if c.get("q_bh") is not None and c["q_bh"] <= 0.05)

    log("coverage / guardrail checks ...")
    cov = check_f3_coverage()
    odds_info = check_odds_hist_atttd()
    maker = check_maker_sim()

    log("frozen_evaluator + blind_recompute on F3 KXNFLTD rows ...")
    frozen_sum, blind_sum = run_frozen_eval(kf_valid, "FBQ692_F3_KXNFLTD_ALL_YES_TAKER")

    # ---------- formal cells with BH/Holm multiplicity ----------
    def ll_val(y, p, base):
        return -(y * np.log(np.clip(base, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(base, 1e-6, 1 - 1e-6))) + \
               (y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(p, 1e-6, 1 - 1e-6)))

    f1 = fold_preds["F1"]
    f2 = fold_preds["F2"]
    f1_llb = boot_both(f1["pred"], ll_val(f1["pred"]["y_td"].values, f1["pred"]["p_model"].values, f1["base"]), SEED + 71)
    f2_llb = boot_both(f2["pred"], ll_val(f2["pred"]["y_td"].values, f2["pred"]["p_model"].values, f2["base"]), SEED + 72)
    f1r_llb = boot_both(f1["pred_rb1"], ll_val(f1["pred_rb1"]["y_td"].values, f1["pred_rb1"]["p_model"].values, f1["base_rb1"]), SEED + 73)
    f2r_llb = boot_both(f2["pred_rb1"], ll_val(f2["pred_rb1"]["y_td"].values, f2["pred_rb1"]["p_model"].values, f2["base_rb1"]), SEED + 74)

    def mk(cell_id, fold, metric, estimate, ci, ci_date, p_gid, p_date, n, n_dates=None, direction=""):
        return dict(cell_id=cell_id, fold=fold, metric=metric, estimate=estimate,
                    ci95=list(ci) if ci is not None else [None, None],
                    ci95_date=list(ci_date) if ci_date is not None else [None, None],
                    n=int(n), n_dates=n_dates, p_value=p_gid, p_value_date=p_date,
                    p_value_gid=p_gid, direction=direction)

    dv1 = f1["mech_vult_vs_bell"]
    dw1 = f1["mech_weakrz_vs_strongrz"]
    dv2 = f2["mech_vult_vs_bell"]
    dw2 = f2["mech_weakrz_vs_strongrz"]
    cells = [
        mk("C01_F1_primary_brier_vs_base", "F1", "delta_brier_vs_base", f1["res_primary"]["delta_brier_vs_base"], f1["res_primary"]["delta_brier_vs_base_ci95"], f1["res_primary"].get("delta_brier_vs_base_ci95_date"), f1["res_primary"]["p_delta_brier_vs_base_le0"], f1["res_primary"].get("p_delta_brier_vs_base_date"), f1["res_primary"]["n"], direction="primary model Brier < base (B1_market_close unavailable on F1)"),
        mk("C02_F1_primary_logloss_vs_base", "F1", "delta_logloss_vs_base", f1["res_primary"]["delta_logloss_vs_base"], f1_llb["ci_gid"], f1_llb["ci_date"], f1["res_primary"]["p_delta_logloss_vs_base_le0"], f1_llb["p_date"], f1["res_primary"]["n"], direction="primary model log-loss < base"),
        mk("C03_F2_primary_brier_vs_base", "F2", "delta_brier_vs_base", f2["res_primary"]["delta_brier_vs_base"], f2["res_primary"]["delta_brier_vs_base_ci95"], f2["res_primary"].get("delta_brier_vs_base_ci95_date"), f2["res_primary"]["p_delta_brier_vs_base_le0"], f2["res_primary"].get("p_delta_brier_vs_base_date"), f2["res_primary"]["n"], direction="primary model Brier < base (B1_market_close unavailable on F2)"),
        mk("C04_F2_primary_logloss_vs_base", "F2", "delta_logloss_vs_base", f2["res_primary"]["delta_logloss_vs_base"], f2_llb["ci_gid"], f2_llb["ci_date"], f2["res_primary"]["p_delta_logloss_vs_base_le0"], f2_llb["p_date"], f2["res_primary"]["n"], direction="primary model log-loss < base"),
        mk("C05_F1_rb1_brier_vs_base", "F1", "delta_brier_vs_base_rb1", f1["res_rb1"]["delta_brier_vs_base"], f1["res_rb1"]["delta_brier_vs_base_ci95"], f1["res_rb1"].get("delta_brier_vs_base_ci95_date"), f1["res_rb1"]["p_delta_brier_vs_base_le0"], f1["res_rb1"].get("p_delta_brier_vs_base_date"), f1["res_rb1"]["n"], direction="RB1 model Brier < base"),
        mk("C06_F1_rb1_logloss_vs_base", "F1", "delta_logloss_vs_base_rb1", f1["res_rb1"]["delta_logloss_vs_base"], f1r_llb["ci_gid"], f1r_llb["ci_date"], f1["res_rb1"]["p_delta_logloss_vs_base_le0"], f1r_llb["p_date"], f1["res_rb1"]["n"], direction="RB1 model log-loss < base"),
        mk("C07_F2_rb1_brier_vs_base", "F2", "delta_brier_vs_base_rb1", f2["res_rb1"]["delta_brier_vs_base"], f2["res_rb1"]["delta_brier_vs_base_ci95"], f2["res_rb1"].get("delta_brier_vs_base_ci95_date"), f2["res_rb1"]["p_delta_brier_vs_base_le0"], f2["res_rb1"].get("p_delta_brier_vs_base_date"), f2["res_rb1"]["n"], direction="RB1 model Brier < base"),
        mk("C08_F2_rb1_logloss_vs_base", "F2", "delta_logloss_vs_base_rb1", f2["res_rb1"]["delta_logloss_vs_base"], f2r_llb["ci_gid"], f2r_llb["ci_date"], f2["res_rb1"]["p_delta_logloss_vs_base_le0"], f2r_llb["p_date"], f2["res_rb1"]["n"], direction="RB1 model log-loss < base"),
        mk("C09_F1_mech_vulture_lt_bellcow", "F1", "hit_rate_diff_vulture_minus_bellcow", dv1.get("estimate"), dv1.get("ci95"), None, dv1.get("p_ge0"), None, f1["subsets"]["rb1_vulture"].get("n", 0) + f1["subsets"]["rb1_bellcow"].get("n", 0), direction="RB1 vulture hit rate < bellcow hit rate (P(diff>=0))",),
        mk("C10_F2_mech_vulture_lt_bellcow", "F2", "hit_rate_diff_vulture_minus_bellcow", dv2.get("estimate"), dv2.get("ci95"), None, dv2.get("p_ge0"), None, f2["subsets"]["rb1_vulture"].get("n", 0) + f2["subsets"]["rb1_bellcow"].get("n", 0), direction="RB1 vulture hit rate < bellcow hit rate (P(diff>=0))",),
        mk("C11_F1_mech_weakrz_gt_strongrz", "F1", "hit_rate_diff_weakrz_minus_strongrz_bellcow", dw1.get("estimate"), dw1.get("ci95"), None, dw1.get("p_le0"), None, f1["subsets"]["rb1_bellcow_weakrz"].get("n", 0) + f1["subsets"]["rb1_bellcow"].get("n", 0), direction="bellcow weak RZ def hit rate > strong RZ def"),
        mk("C12_F2_mech_weakrz_gt_strongrz", "F2", "hit_rate_diff_weakrz_minus_strongrz_bellcow", dw2.get("estimate"), dw2.get("ci95"), None, dw2.get("p_le0"), None, f2["subsets"]["rb1_bellcow_weakrz"].get("n", 0) + f2["subsets"]["rb1_bellcow"].get("n", 0), direction="bellcow weak RZ def hit rate > strong RZ def"),
        mk("C13_F3_model_brier_vs_ask", "F3", "delta_brier_vs_ask", f3_ask["delta_brier_vs_ask"], f3_ask["delta_brier_vs_ask_ci95"], f3_ask["delta_brier_vs_ask_ci95_date"], f3_ask["p_delta_brier_vs_ask_le0"], f3_ask["p_delta_brier_vs_ask_le0_date"], f3_ask["n"], f3_ask["n_dates"], direction="model Brier < real Kalshi ask Brier"),
        mk("C14_F3_model_logloss_vs_ask", "F3", "delta_logloss_vs_ask", f3_ask["delta_logloss_vs_ask"], f3_ask["delta_logloss_vs_ask_ci95"], f3_ask["delta_logloss_vs_ask_ci95_date"], f3_ask["p_delta_logloss_vs_ask_le0"], f3_ask["p_delta_logloss_vs_ask_le0_date"], f3_ask["n"], f3_ask["n_dates"], direction="model log-loss < real Kalshi ask log-loss"),
        mk("C15_F3_model_brier_vs_mid", "F3", "delta_brier_vs_mid", f3_mid["delta_brier_vs_mid"], f3_mid["delta_brier_vs_mid_ci95"], f3_mid["delta_brier_vs_mid_ci95_date"], f3_mid["p_delta_brier_vs_mid_le0"], f3_mid["p_delta_brier_vs_mid_le0_date"], f3_mid["n"], f3_mid["n_dates"], direction="model Brier < Kalshi mid Brier"),
        mk("C16_F3_model_logloss_vs_mid", "F3", "delta_logloss_vs_mid", f3_mid["delta_logloss_vs_mid"], f3_mid["delta_logloss_vs_mid_ci95"], f3_mid["delta_logloss_vs_mid_ci95_date"], f3_mid["p_delta_logloss_vs_mid_le0"], f3_mid["p_delta_logloss_vs_mid_le0_date"], f3_mid["n"], f3_mid["n_dates"], direction="model log-loss < Kalshi mid log-loss"),
        mk("C17_F3_target_no_roi", "F3", "roi_post_fee", band_no.get("roi_post_fee"), band_no.get("roi_post_fee_ci95"), band_no.get("roi_post_fee_ci95_date"), band_no.get("p_roi_le0"), band_no.get("p_roi_le0_date"), band_no.get("n", 0), band_no.get("n_dates"), direction="RB1 vulture NO 83-95c post-fee ROI > 0 (diagnostic)"),
        mk("C18_F3_target_no_edge", "F3", "hit_minus_ask_plus_fee", band_no.get("edge_hit_minus_cost"), band_no.get("edge_ci95"), band_no.get("edge_ci95_date"), band_no.get("p_edge_le0"), band_no.get("p_edge_le0_date"), band_no.get("n", 0), band_no.get("n_dates"), direction="RB1 vulture NO 83-95c hit > ask+fee"),
        mk("C19_F3_target_yes_roi", "F3", "roi_post_fee", band_yes_35.get("roi_post_fee"), band_yes_35.get("roi_post_fee_ci95"), band_yes_35.get("roi_post_fee_ci95_date"), band_yes_35.get("p_roi_le0"), band_yes_35.get("p_roi_le0_date"), band_yes_35.get("n", 0), band_yes_35.get("n_dates"), direction="RB1 bellcow weakRZ YES 35-65c post-fee ROI > 0 (diagnostic)"),
        mk("C20_F3_target_yes_edge", "F3", "hit_minus_ask_plus_fee", band_yes_35.get("edge_hit_minus_cost"), band_yes_35.get("edge_ci95"), band_yes_35.get("edge_ci95_date"), band_yes_35.get("p_edge_le0"), band_yes_35.get("p_edge_le0_date"), band_yes_35.get("n", 0), band_yes_35.get("n_dates"), direction="RB1 bellcow weakRZ YES 35-65c hit > ask+fee"),
        mk("C21_F3_rb1_no_all_roi", "F3", "roi_post_fee", bands["rb1_no_83_95"].get("roi_post_fee"), bands["rb1_no_83_95"].get("roi_post_fee_ci95"), bands["rb1_no_83_95"].get("roi_post_fee_ci95_date"), bands["rb1_no_83_95"].get("p_roi_le0"), bands["rb1_no_83_95"].get("p_roi_le0_date"), bands["rb1_no_83_95"].get("n", 0), bands["rb1_no_83_95"].get("n_dates"), direction="all RB1 NO 83-95c post-fee ROI > 0"),
        mk("C22_F3_rb1_yes_all_roi", "F3", "roi_post_fee", bands["rb1_yes_35_65"].get("roi_post_fee"), bands["rb1_yes_35_65"].get("roi_post_fee_ci95"), bands["rb1_yes_35_65"].get("roi_post_fee_ci95_date"), bands["rb1_yes_35_65"].get("p_roi_le0"), bands["rb1_yes_35_65"].get("p_roi_le0_date"), bands["rb1_yes_35_65"].get("n", 0), bands["rb1_yes_35_65"].get("n_dates"), direction="all RB1 YES 35-65c post-fee ROI > 0"),
        mk("C23_F3_all_valid_yes_roi", "F3", "roi_post_fee", bands["all_valid_yes"].get("roi_post_fee"), bands["all_valid_yes"].get("roi_post_fee_ci95"), bands["all_valid_yes"].get("roi_post_fee_ci95_date"), bands["all_valid_yes"].get("p_roi_le0"), bands["all_valid_yes"].get("p_roi_le0_date"), bands["all_valid_yes"].get("n", 0), bands["all_valid_yes"].get("n_dates"), direction="all valid YES post-fee ROI > 0"),
        mk("C24_F3_no_ceiling_roi", "F3", "roi_post_fee", bands["no_ceiling"].get("roi_post_fee"), bands["no_ceiling"].get("roi_post_fee_ci95"), bands["no_ceiling"].get("roi_post_fee_ci95_date"), bands["no_ceiling"].get("p_roi_le0"), bands["no_ceiling"].get("p_roi_le0_date"), bands["no_ceiling"].get("n", 0), bands["no_ceiling"].get("n_dates"), direction="NO ask>=0.80 post-fee ROI > 0"),
        mk("C25_F3_model_selected_roi", "F3", "roi_post_fee", bands["model_selected_yes"].get("roi_post_fee"), bands["model_selected_yes"].get("roi_post_fee_ci95"), bands["model_selected_yes"].get("roi_post_fee_ci95_date"), bands["model_selected_yes"].get("p_roi_le0"), bands["model_selected_yes"].get("p_roi_le0_date"), bands["model_selected_yes"].get("n", 0), bands["model_selected_yes"].get("n_dates"), direction="model-selected YES post-fee ROI > 0"),
    ]
    cells = add_cells_multiplicity(cells)
    byid = {c["cell_id"]: c for c in cells}

    # ---------- gates ----------
    hist_b1_available = bool(odds_info.get("b1_market_close_available", False))
    q_beat = lambda cid: bool(byid[cid].get("q_bh") is not None and byid[cid]["q_bh"] <= 0.05 and
                              byid[cid]["ci95"][0] is not None and byid[cid]["ci95"][0] > 0)
    f1_b1_pass = bool(hist_b1_available and q_beat("C01_F1_primary_brier_vs_base") and q_beat("C02_F1_primary_logloss_vs_base"))
    f2_b1_pass = bool(hist_b1_available and q_beat("C03_F2_primary_brier_vs_base") and q_beat("C04_F2_primary_logloss_vs_base"))
    hist_b1_pass = bool(f1_b1_pass and f2_b1_pass)
    nfl_f3_dates = int(kf_valid["game_date"].nunique()) if len(kf_valid) else 0
    nfl_f3_gate = bool(cov.get("global_f3_coverage_gate", False) and
                       cov.get("nfl_kxnfltd_recorder_present", False) and nfl_f3_dates >= 15)
    f3_roi_cells = ["C17_F3_target_no_roi", "C19_F3_target_yes_roi", "C21_F3_rb1_no_all_roi",
                    "C22_F3_rb1_yes_all_roi", "C23_F3_all_valid_yes_roi",
                    "C24_F3_no_ceiling_roi", "C25_F3_model_selected_roi"]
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
    diagnosis = ("F1/F2 have zero historical real-vig ATTD rows (odds_hist.db NFL markets are "
                 "reception_yds/receptions/rush_yds only; fs_parlay_legs has zero touchdown rows) "
                 "and no historical Kalshi mid, so B1_market_close is unavailable and the mandatory "
                 "F1/F2 dual-baseline beat gate cannot pass. KXNFLTD is absent from quote_time_log "
                 "and results.jsonl (0 rows); supplementary Dec-2026 real-ask captures cover only "
                 "%s ET dates (<15-date F3 gate). shadow_sim has 0 NFL rows so maker sim is not "
                 "estimable. Local PBP exists for 2023-2026 only (no 2020-2022 PBP locally; 2020-2026 "
                 "weekly outcome-only panel used for coverage)." % nfl_f3_dates)

    out_cov = outcome_only_panel()
    kf_dates = sorted(kf_all["game_date"].dropna().astype(str).unique().tolist()) if len(kf_all) else []
    kf_valid_dates = sorted(kf_valid["game_date"].dropna().astype(str).unique().tolist()) if len(kf_valid) else []
    meta = dict(
        study="FBQ-692",
        title="NFL ATTD Sharp Filter: Pure Goal-Line Bellcows vs Vultured Backfields on 35-65c YES & 83-95c NO",
        generated_utc=datetime.now(timezone.utc).isoformat(),
        runtime_sec=round(time.time() - T0, 1),
        data_provenance=dict(
            pbp="research/nfl_specialist/ns9_cos028/raw/play_by_play_{2023..2026}.csv.gz (REG; 2026 wk1-15; 2020-2022 PBP absent locally)",
            weekly_stats="data/raw/nfl_week_{2023..2026}.csv (REG; 2026 through wk16 as played)",
            games="data/raw/nfl_games.csv (2023-2026 REG; closing spread/total, roof)",
            snaps="data/raw/nfl_v2/snap_counts_{2023..2026}.csv (REG; offense_pct lagged only)",
            kalshi_atttd="KXNFLTD 1+ real asks: Dec-17 capture /workspace/nfl_td_1217/kalshi_td4.json (Dec 17,19,20,21) + exp254_forward snaps/results (Dec 10, Dec 25); supplementary only, fails 15+ ET-date gate",
            odds_hist="data/odds_hist.db?mode=ro (real-vig markets; no ATTD market present)",
            quote_time_log="research/model_continuous/quote_time_log/log/*.parquet",
            results_jsonl="research/forward_tracker/results.jsonl",
            shadow_sim="research/freebuff_runs/fbq404_work/shadow_sim.parquet",
            label_rule="anytime TD = rushing_tds + receiving_tds >= 1 (return/ST TDs excluded; matches KXNFLTD 1+)"),
        feature_blocks=dict(core=CORE_FEATURES, vulture=VULTURE_COLS,
                            rb1_model=RB1_FEATURES, creative_t2735u=CREATIVE_COLS,
                            primary_n=len(PRIMARY_FEATURES),
                            creative_model_n=len(CREATIVE_MODEL_FEATURES)),
        leakage_guard=dict(
            lag_rule="all player/team/defense features use only (season<target) or (season==target and week<target_week); prior seasons weighted 0.5^season_gap",
            rb1_rule="RB1 = top RB on team-week by strictly prior weighted inside-5 carries (tiebreak prior carries, prior targets)",
            vulture_definition="non-RB1 inside-5 carry share >= 0.35 (QB + backup RB competing)",
            bellcow_definition="non-RB1 inside-5 carry share < 0.35",
            weak_rz_def_definition="opponent prior i5 rush TD allowed rate >= %.2f (fixed causal threshold)" % WEAK_RZ_I5_THRESH,
            same_game_cols_used=[],
            forbidden_cols_not_used=["wopr", "current-week target_share", "current-week air_yards_share",
                                     "current-week snap_pct", "same-game carries/targets/TDs"],
            current_game_inputs=["pregame spread_line", "total_line", "team_implied_total", "home_flag", "roof/dome"],
        ),
    )
    data_coverage = dict(
        global_f3=cov,
        nfl_kxnfltd_f3=dict(
            dec17_capture=dec17_info, exp254_capture=exp_info,
            n_rows_all=int(len(kf_all)), n_resolvable_spread_ok=int(len(kf_valid)),
            n_dates_all=len(kf_dates), dates_all=kf_dates,
            n_dates_valid=len(kf_valid_dates), dates_valid=kf_valid_dates,
            n_unmatched=int(n_unres), n_non_skill_excluded=int(n_non_skill),
            n_spread_gt_005_excluded=int((~kf_all["spread_ok"]).sum()) if len(kf_all) else 0,
            n_price_invalid_excluded=int((~kf_all["price_ok"]).sum()) if len(kf_all) else 0,
            gate_15_et_dates=bool(nfl_f3_gate),
            recorder_note="KXNFLTD rows in quote_time_log=0 and results.jsonl=0; Dec-17 capture + exp254 captures are supplementary only (6 ET dates) and cannot satisfy the 15+ ET slate_date F3 gate.",
        ),
        realvig_atttd=odds_info,
        pbp_coverage={"2023": "present", "2024": "present", "2025": "present", "2026": "present (wk1-15)",
                      "2020": "absent locally", "2021": "absent locally", "2022": "absent locally"},
        outcome_only_2020_2026=out_cov,
        translated_main_fair_used=0,
        nov_28_29_excluded=True,
        et_rule="historical nflverse gameday is ET game date; exp254/dec17 captures mapped to games gameday ET; no raw UTC slice",
    )
    fold_results = dict(
        F1_primary=f1["res_primary"], F1_rb1=f1["res_rb1"],
        F1_subsets=dict(rb1_all=f1["subsets"]["rb1_all"], rb1_vulture=f1["subsets"]["rb1_vulture"], rb1_bellcow=f1["subsets"]["rb1_bellcow"], rb1_bellcow_weakrz=f1["subsets"]["rb1_bellcow_weakrz"], rb1_vulture_strongrz=f1["subsets"]["rb1_vulture_strongrz"], qb=f1["subsets"]["qb"]),
        F1_mechanism=dict(vulture_minus_bellcow=dv1, weakrz_minus_strongrz_bellcow=dw1),
        F2_primary=f2["res_primary"], F2_rb1=f2["res_rb1"],
        F2_subsets=dict(rb1_all=f2["subsets"]["rb1_all"], rb1_vulture=f2["subsets"]["rb1_vulture"], rb1_bellcow=f2["subsets"]["rb1_bellcow"], rb1_bellcow_weakrz=f2["subsets"]["rb1_bellcow_weakrz"], rb1_vulture_strongrz=f2["subsets"]["rb1_vulture_strongrz"], qb=f2["subsets"]["qb"]),
        F2_mechanism=dict(vulture_minus_bellcow=dv2, weakrz_minus_strongrz_bellcow=dw2),
        F3_2026_real_ask_supplementary=dict(
            market_vs_ask=f3_ask, market_vs_mid=f3_mid, bands=bands,
            base_rate=base_f3,
            dates=kf_valid_dates,
            n_rows=int(len(kf_valid)), n_dates=int(len(kf_valid_dates)),
            certifying=bool(nfl_f3_gate)),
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
            f1_beats_b1=bool(hist_b1_available and q_beat("C01_F1_primary_brier_vs_base") and q_beat("C02_F1_primary_logloss_vs_base")),
            f2_beats_b1=bool(hist_b1_available and q_beat("C03_F2_primary_brier_vs_base") and q_beat("C04_F2_primary_logloss_vs_base")),
            f3_15_et_dates=bool(nfl_f3_dates >= 15 and cov.get("nfl_kxnfltd_recorder_present", False)),
            f3_positive_net_fee_roi_ci_bh=bool(f3_taker_pass)),
        diagnosis=diagnosis,
    )
    res = dict(
        meta=meta, data_coverage=data_coverage, fold_results=fold_results,
        ablations=dict(vulture=vulture_ablation, creative=creative_ablation),
        creative_candidates=cand, formal_cells=cells,
        maker_sim=maker, frozen_evaluator=frozen_sum, blind_recompute=blind_sum,
        gate=gates,
        artifacts=dict(script="research/freebuff_runs/%s.py" % PREFIX,
                       report="research/freebuff_runs/%s.md" % PREFIX,
                       metrics="research/freebuff_runs/%s.json" % PREFIX),
        disk_hygiene=dict(oos_predictions_kept=False,
                          note="No raw prediction dumps kept; temp frozen-eval files deleted in finally; not an EDGE winner."),
    )
    res = _json_clean(res)
    out_json = safe_out(OUT_JSON)
    out_md = safe_out(OUT_MD)
    with open(out_json, "w") as fh:
        json.dump(res, fh, indent=1, allow_nan=False)

    # ---------- markdown report ----------
    md = []
    md.append("# FBQ-692: NFL ATTD Sharp Filter -- Pure Goal-Line Bellcows vs Vultured Backfields (35-65c YES & 83-95c NO)\n")
    md.append("Research only. Zero live wiring. Read-only inputs only. Local Python/NumPy/SciPy/DuckDB compute.")
    md.append("Generated: %s\n" % meta["generated_utc"])
    md.append("**Verdict: %s** (EDGE=%s, DEPLOYABLE_FIX=%s)\n" % (verdict, edge_pass, deployable))
    md.append("## 1. Pass/Fail Gate\n")
    md.append("| Gate | Result | Evidence |")
    md.append("|---|---|---|")
    md.append("| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **%s** | historical real-vig ATTD rows=0 (odds_hist NFL markets=%s; ATTD rows=%s); B1 unavailable |" % (
        bool(hist_b1_pass), odds_info.get("nfl_markets"), odds_info.get("atttd_rows")))
    md.append("| Beats Kalshi mid F1/F2 & F3 | **False** | historical NFL prop Kalshi mid absent; quote_time_log KXNFLTD rows=%s; supplementary captures %s ET dates (<15) |" % (
        cov.get("quote_time_log", {}).get("kxnfltd_rows"), nfl_f3_dates))
    md.append("| Positive net-of-fee real-ask ROI on 15+ ET-date Dec-2026 F3 | **%s** | F3 gate=%s (global Dec ET dates=%s, KXNFLTD recorder rows=0; supplementary dates=%s) |" % (
        f3_taker_pass, nfl_f3_gate, cov.get("quote_time_log", {}).get("n_et_dates"), nfl_f3_dates))
    md.append("| Fill-conditional maker AS / ROI | **Not eligible** | shadow_sim rows=%s dates=%s NFL rows=%s |" % (
        maker.get("rows_total"), maker.get("n_dates"), maker.get("nfl_rows")))
    md.append("| **Final verdict** | **%s** | formal cells=%d, BH q<=0.05=%d, Holm q<=0.05=%d |\n" % (
        verdict, len(cells), sum(1 for c in cells if c.get("q_bh", 1) <= 0.05),
        sum(1 for c in cells if c.get("p_holm", 1) <= 0.05)))
    md.append("## 2. Coverage & CoS-064 Guardrails\n")
    q = cov.get("quote_time_log", {})
    rj = cov.get("results_jsonl", {})
    md.append("- Global Dec-2026 F3 coverage: quote_time_log pregame legs=%s over %s ET dates (%s..%s); results.jsonl rows=%s tickers=%s; global gate(15+ dates, 23k+ legs)=%s; Nov 28-29 excluded." % (
        q.get("n_leg_sides"), q.get("n_et_dates"), q.get("min_et"), q.get("max_et"),
        rj.get("n_rows"), rj.get("n_tickers"), cov.get("global_f3_coverage_gate")))
    md.append("- NFL KXNFLTD recorder coverage: quote_time_log KXNFLTD rows=%s, results.jsonl NFL rows=%s / KXNFLTD=%s -> recorder_present=%s. Supplementary real-ask captures: Dec-17 capture (%s markets/%s events) + exp254 snapshots (Dec 10, Dec 25; %s matched tickers, %s with results) -> valid panel n=%s over %s ET dates (%s); **15+ ET-date F3 gate=%s**." % (
        q.get("kxnfltd_rows"), rj.get("nfl_rows"), rj.get("kxnfltd_rows"),
        cov.get("nfl_kxnfltd_recorder_present"), dec17_info.get("n_markets_1plus"),
        dec17_info.get("n_events"), exp_info.get("n_matched"), exp_info.get("n_with_results"),
        len(kf_valid), nfl_f3_dates, ",".join(kf_valid_dates), nfl_f3_gate))
    md.append("- Real-vig ATTD market check: odds_hist.db NFL markets=%s; ATTD/touchdown rows=%s; fs_parlay_legs NFL rows=%s / touchdown rows=%s -> B1_market_close available=%s; translated_main_fair rows used=0." % (
        odds_info.get("nfl_markets"), odds_info.get("atttd_rows"),
        odds_info.get("fs_parlay_legs_nfl_rows"), odds_info.get("fs_parlay_legs_atttd_rows"), hist_b1_available))
    md.append("- PBP coverage: local PBP exists 2023-2026 only (no 2020-2022 PBP locally). Outcome-only 2020-2026 weekly panel classified RB1 by prior weighted carries: %s." % (
        "; ".join("%s rb1_hit=%s" % (y, fmt(out_cov[y].get("rb1_hit_rate"), 4)) for y in sorted(out_cov))))
    md.append("- F3 exclusions: spread>0.05=%s, price invalid=%s, unmatched/unresolved=%s, non-skill=%s, DNP excluded; exact ceil taker fee applied.\n" % (
        data_coverage["nfl_kxnfltd_f3"]["n_spread_gt_005_excluded"],
        data_coverage["nfl_kxnfltd_f3"]["n_price_invalid_excluded"],
        data_coverage["nfl_kxnfltd_f3"]["n_unmatched"],
        data_coverage["nfl_kxnfltd_f3"]["n_non_skill_excluded"]))
    md.append("## 3. Features (strictly lagged) and model\n")
    md.append("- Label: anytime TD = rushing_tds + receiving_tds >= 1. PBP 2023-2026 REG; weekly stats through 2026 wk16 as played; pregame spread/total/roof; snap counts lagged only.")
    md.append("- RB1 rule: top RB on each team-week by strictly prior weighted inside-5 carries (tiebreak prior carries, prior targets). Vulture flag = non-RB1 inside-5 carry share >= %.2f (QB + backup RB competing); bellcow flag = non-RB1 share < %.2f; weak RZ run defense flag = opponent prior i5 rush TD allowed rate >= %.2f." % (
        VULTURE_THRESH, VULTURE_THRESH, WEAK_RZ_I5_THRESH))
    md.append("- Core (%d): %s." % (len(CORE_FEATURES), ", ".join(CORE_FEATURES)))
    md.append("- Vulture/RB1 block (%d): %s." % (len(VULTURE_COLS), ", ".join(VULTURE_COLS)))
    md.append("- RB1-specific model features (%d): %s." % (len(RB1_FEATURES), ", ".join(RB1_FEATURES)))
    md.append("- Creative t2735u candidates (%d): %s." % (len(CREATIVE_COLS), ", ".join(CREATIVE_COLS)))
    md.append("- Model: Stage-1 team TD Poisson + Stage-2 player TD Poisson (log lambda_team offset) on PRIMARY_FEATURES; separate RB1-only Stage-2 model; train-only Platt calibration. F1 trains 2023, F2 trains 2023-2024 (zero gid overlap).\n")
    md.append("## 4. F1/F2 OOS calibration & mechanism (B=%d game/date clustered bootstrap)\n" % B_BOOT)
    md.append("| Fold | Model | n | games | Hit | Base | Brier model | Brier base | dBrier [gid CI] | p | LogLoss model | dLL [gid CI] | ECE |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for fold, fobj in (("F1 2024", f1), ("F2 2025", f2)):
        for lab, rkey in (("PRIMARY", "res_primary"), ("RB1_ONLY", "res_rb1")):
            r = fobj[rkey]
            md.append("| %s | %s | %d | %d | %.4f | %.4f | %.4f | %.4f | %.4f %s | %.5f | %.4f | %.4f %s | %.4f |" % (
                fold, lab, r["n"], r["n_games"], r["hit_rate"], r.get("base_rate", float("nan")),
                r["brier"], r.get("brier_base", float("nan")), r["delta_brier_vs_base"],
                fmt(r.get("delta_brier_vs_base_ci95")), r.get("p_delta_brier_vs_base_le0", float("nan")),
                r["log_loss"], r.get("delta_logloss_vs_base", float("nan")),
                fmt(r.get("delta_logloss_vs_base_ci95")), r["ece_10bin"]))
    md.append("- B1_market_close is unavailable on F1/F2 (zero real-vig ATTD rows), so these rows are calibration evidence only, not a market-beat claim.\n")
    md.append("| Fold | RB1 subset | n | Hit rate | Mean model p | Brier |")
    md.append("|---|---|---|---|---|---|")
    for fold, fobj in (("F1 2024", f1), ("F2 2025", f2)):
        for sk in ("rb1_all", "rb1_vulture", "rb1_bellcow", "rb1_bellcow_weakrz", "rb1_vulture_strongrz"):
            st = fobj["subsets"][sk]
            if st.get("n", 0) == 0:
                continue
            md.append("| %s | %s | %d | %.4f | %.4f | %.4f |" % (
                fold, sk, st["n"], st["hit_rate"], st["mean_pred"], st["brier"]))
    md.append("- Mechanism hit-rate differences: F1 vulture-bellcow=%s (CI %s, p_vulture_lower=%.4f); F1 weakRZ-strongRZ bellcow=%s (CI %s, p=%.4f); F2 vulture-bellcow=%s (CI %s, p_vulture_lower=%.4f); F2 weakRZ-strongRZ bellcow=%s (CI %s, p=%.4f).\n" % (
        fmt(dv1.get("estimate")), fmt(dv1.get("ci95")), dv1.get("p_ge0", float("nan")),
        fmt(dw1.get("estimate")), fmt(dw1.get("ci95")), dw1.get("p_le0", float("nan")),
        fmt(dv2.get("estimate")), fmt(dv2.get("ci95")), dv2.get("p_ge0", float("nan")),
        fmt(dw2.get("estimate")), fmt(dw2.get("ci95")), dw2.get("p_le0", float("nan"))))
    md.append("- Ablations F1+F2: no-vulture vs primary dBrier=%s CI %s p=%s; +creative vs primary dBrier=%s CI %s p=%s; creative univariate WF hits=%d/%d.\n" % (
        fmt(vulture_ablation["delta_brier_benefit"]), fmt(vulture_ablation["ci95"]),
        fmt(vulture_ablation["p_le0"], 5), fmt(creative_ablation["delta_brier_benefit"]),
        fmt(creative_ablation["ci95"]), fmt(creative_ablation["p_le0"], 5), cand_hits, len(cand)))
    md.append("## 5. F3 Dec-2026 supplementary real-ask diagnostic (non-certifying; %s ET dates < 15)\n" % nfl_f3_dates)
    md.append("- Model vs real ask: n=%s dates=%s dBrier=%s CI %s p=%s; dLL=%s CI %s p=%s." % (
        f3_ask["n"], f3_ask["n_dates"], fmt(f3_ask["delta_brier_vs_ask"]),
        fmt(f3_ask["delta_brier_vs_ask_ci95"]), fmt(f3_ask["p_delta_brier_vs_ask_le0"], 5),
        fmt(f3_ask["delta_logloss_vs_ask"]), fmt(f3_ask["delta_logloss_vs_ask_ci95"]),
        fmt(f3_ask["p_delta_logloss_vs_ask_le0"], 5)))
    md.append("- Model vs Kalshi mid: n=%s dates=%s dBrier=%s CI %s p=%s; dLL=%s CI %s p=%s." % (
        f3_mid["n"], f3_mid["n_dates"], fmt(f3_mid["delta_brier_vs_mid"]),
        fmt(f3_mid["delta_brier_vs_mid_ci95"]), fmt(f3_mid["p_delta_brier_vs_mid_le0"], 5),
        fmt(f3_mid["delta_logloss_vs_mid"]), fmt(f3_mid["delta_logloss_vs_mid_ci95"]),
        fmt(f3_mid["p_delta_logloss_vs_mid_le0"], 5)))
    md.append("\n| Arm | Side | n | games | dates | Hit | mean ask | mean ask+fee | ROI post-fee [gid CI] | ROI CI date | p_roi | BH q |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for bname, b in bands.items():
        if b.get("n", 0) == 0:
            md.append("| %s | %s | 0 | - | - | - | - | - | - | - | - | - |" % (bname, b.get("side", "yes")))
            continue
        cid = None
        bmap = {"target_rb1_vulture_no_83_95": "C17_F3_target_no_roi", "target_rb1_bellcow_weakrz_yes_35_65": "C19_F3_target_yes_roi"}
        qv = byid[bmap[bname]]["q_bh"] if bname in bmap else None
        md.append("| %s | %s | %d | %d | %d | %s | %s | %s | %s %s | %s | %s | %s |" % (
            bname, b.get("side", "yes"), b["n"], b["n_games"], b["n_dates"],
            fmt(b.get("hit_rate")), fmt(b.get("mean_ask")), fmt(b.get("mean_ask_plus_fee")),
            fmt(b.get("roi_post_fee")), fmt(b.get("roi_post_fee_ci95")),
            fmt(b.get("roi_post_fee_ci95_date")), fmt(b.get("p_roi_le0"), 5), fmt(qv, 4)))
    md.append("\n## 6. Maker simulation check\n")
    md.append("- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: rows=%s dates=%s sports=%s NFL rows=%s / KXNFLTD rows=%s -> available=%s. %s\n" % (
        maker.get("rows_total"), maker.get("n_dates"), maker.get("sport_counts"),
        maker.get("nfl_rows"), maker.get("kxnfltd_rows"), maker.get("available"), maker.get("note")))
    fd = maker.get("full_shadow_diagnostic")
    if fd:
        md.append("- Full shadow_sim diagnostic (not NFL, not a claim): n=%s dates=%s fill_rate=%s y_fill=%s adverse_vs_all=%s roi_fill_ceil=%s CI_gid=%s CI_gid_ADV=%s.\n" % (
            fd.get("n"), fd.get("n_dates"), fmt(fd.get("fill_rate")), fmt(fd.get("y_fill")),
            fmt(fd.get("adverse_vs_all")), fmt(fd.get("roi_fill_ceil")),
            fmt(fd.get("ci_gid_roi_fill_ceil")), fmt(fd.get("ci_gid_adverse_vs_all"))))
    md.append("## 7. Verification (frozen_evaluator + blind_recompute)\n")
    md.append("- frozen_evaluator rows=%s dates=%s metrics=%s." % (
        frozen_sum.get("preds_rows"), frozen_sum.get("n_dates"), frozen_sum.get("metrics")))
    md.append("- blind_recompute result=%s (reproduction check only; no EDGE); temp prediction/eval dumps deleted.\n" % (
        (blind_sum or {}).get("result")))
    md.append("## 8. Diagnosis & next steps\n")
    md.append("- %s" % diagnosis)
    md.append("- Restore KXNFLTD real quotes into quote_time_log/results.jsonl across 15+ ET dates (or add historical ATTD market closes to odds_hist.db) so the mandatory dual-baseline and 15+ date F3 gates become testable; then re-test the RB1 vulture/bellcow filter and maker fill-conditional adverse selection.\n")
    out_md_path = safe_out(OUT_MD)
    with open(out_md_path, "w") as fh:
        fh.write("\n".join(md))

    # ---------- 5-line verified summary appended to MASTER_FINDINGS.md ----------
    try:
        marker = "FBQ-692 verified summary"
        existing = open(MASTER_PATH).read() if os.path.exists(MASTER_PATH) else ""
        if True:
            n_q05 = sum(1 for c in cells if c.get("q_bh", 1) <= 0.05)
            summ = [
                "<!-- FBQ-692 verified summary -->",
                "1. **Verdict: %s** (EDGE=%s, DEPLOYABLE_FIX=%s); FBQ-692 NFL ATTD RB1 inside-5 vulture/bellcow filter (non-RB1 inside-5 carry share >=35%% = vulture/nO 83-95c; bellcow<35%% + weak RZ run defense = YES 35-65c) + creative t2735u candidates; formal tests=%d, BH q<=0.05=%d, Holm q<=0.05=%d; B=2000 gid/ET-date clustered bootstrap." % (verdict, edge_pass, deployable, len(cells), n_q05, sum(1 for c in cells if c.get("p_holm", 1) <= 0.05)),
                "2. **Coverage/guardrails:** quote_time_log pregame legs=%s over %s ET dates; results.jsonl rows=%s; global F3 gate=%s; KXNFLTD recorder rows=0 (quote_time_log/results) -> supplementary captures (Dec-17 capture + exp254 Dec 10/25) n_valid=%s over %s ET dates (<15); odds_hist real-vig ATTD rows=%s, fs_parlay_legs touchdown rows=%s; translated_main_fair used=0; Nov 28-29 excluded; local PBP 2023-2026 only." % (q.get("n_leg_sides"), q.get("n_et_dates"), rj.get("n_rows"), cov.get("global_f3_coverage_gate"), len(kf_valid), nfl_f3_dates, odds_info.get("atttd_rows"), odds_info.get("fs_parlay_legs_atttd_rows")),
                "3. **F1/F2 OOS:** B1_market_close unavailable (0 historical real-vig ATTD rows) -> F1/F2 B1 beat=False, dual-baseline pass=False; calibration vs base: F1 primary dBrier=%s CI %s, F1 RB1 dBrier=%s CI %s; F2 primary dBrier=%s CI %s, F2 RB1 dBrier=%s CI %s; mechanism F1 vulture-bellcow=%s, F2 vulture-bellcow=%s; vulture ablation dBrier=%s CI %s; creative univariate hits=%d/%d." % (fmt(f1["res_primary"]["delta_brier_vs_base"]), fmt(f1["res_primary"]["delta_brier_vs_base_ci95"]), fmt(f1["res_rb1"]["delta_brier_vs_base"]), fmt(f1["res_rb1"]["delta_brier_vs_base_ci95"]), fmt(f2["res_primary"]["delta_brier_vs_base"]), fmt(f2["res_primary"]["delta_brier_vs_base_ci95"]), fmt(f2["res_rb1"]["delta_brier_vs_base"]), fmt(f2["res_rb1"]["delta_brier_vs_base_ci95"]), fmt(dv1.get("estimate")), fmt(dv2.get("estimate")), fmt(vulture_ablation["delta_brier_benefit"]), fmt(vulture_ablation["ci95"]), cand_hits, len(cand)),
                "4. **F3 real-ask & maker sim:** F3 15+ date gate=False; diagnostic n=%s across %s ET dates: target RB1 vulture NO 83-95c n=%s ROI=%s CI %s; target RB1 bellcow weakRZ YES 35-65c n=%s ROI=%s CI %s; model vs ask dBrier=%s; shadow_sim rows=%s dates=%s NFL rows=0 -> maker sim not estimable, no maker claim." % (len(kf_valid), nfl_f3_dates, band_no.get("n"), fmt(band_no.get("roi_post_fee")), fmt(band_no.get("roi_post_fee_ci95")), band_yes_35.get("n"), fmt(band_yes_35.get("roi_post_fee")), fmt(band_yes_35.get("roi_post_fee_ci95")), fmt(f3_ask["delta_brier_vs_ask"]), maker.get("rows_total"), maker.get("n_dates")),
                "5. **Artifacts/guardrails:** `%s.py`, `%s.json`, `%s.md`, this append; frozen_evaluator+blind_recompute=%s with temp preds deleted; read-only SQLite/parquet only; no live wiring/API/secrets/bets/git push." % (PREFIX, PREFIX, PREFIX, (blind_sum or {}).get("result")),
            ]
            new_block = "\n".join(summ) + "\n"
            start = existing.find("<!-- " + marker + " -->")
            if start != -1:
                nxt = existing.find("\n<!-- ", start + 5)
                block_end = (nxt + 1) if nxt != -1 else len(existing)
                new_existing = existing[:start] + new_block + existing[block_end:]
            else:
                new_existing = existing.rstrip("\n") + "\n\n" + new_block
            with open(MASTER_PATH, "w") as fh:
                fh.write(new_existing)
    except Exception as e:
        log("MASTER append failed: %s" % e)

    log("verdict=%s | formal=%d | F1 dBrier=%s | F2 dBrier=%s | F3 n=%d dates=%d | target_no n=%s roi=%s | target_yes n=%s roi=%s | maker_avail=%s" % (
        verdict, len(cells), fmt(f1["res_primary"]["delta_brier_vs_base"]),
        fmt(f2["res_primary"]["delta_brier_vs_base"]), len(kf_valid), nfl_f3_dates,
        band_no.get("n"), fmt(band_no.get("roi_post_fee")),
        band_yes_35.get("n"), fmt(band_yes_35.get("roi_post_fee")), maker.get("available")))
    log("wrote %s and %s" % (out_json, out_md_path))


if __name__ == "__main__":
    main()







