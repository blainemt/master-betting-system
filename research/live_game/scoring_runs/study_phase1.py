#!/usr/bin/env python3
"""NBA scoring-run prediction study, Phase 1 (Stage 1: play-by-play predictability).

Preregistration: research/live_game/scoring_runs/PREREG_nba_scoring_runs_v1.md
Paper only. Reads local play-by-play files read-only. Opens no database. No network.
Writes only under research/live_game/scoring_runs/.

Usage
  python3 study_phase1.py --audit                 # inventory + feature-availability audit
  python3 study_phase1.py --dry-run 8             # parse 8 games, print sanity checks
  python3 study_phase1.py --full                  # full Stage 1 (extract, baseline, ablations)
"""
import argparse
import glob
import gzip
import json
import math
import os
import pickle
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/live_game/scoring_runs")
RAW_SUMMARY = os.path.join(ROOT, "data/raw/nba_v2/summary")
CACHE_SUMMARY = os.path.join(ROOT, "research/nba_specialist/blowout_mixture/cache/summary")
FWD_GLOB = os.path.join(ROOT, "research/live_game/forward/*/espn_summary")
SLIM = os.path.join(ROOT, "data/nba_factors/summary_slim")
PLAYER_FEATURES = os.path.join(ROOT, "data/nba_factors/player_features.pkl")

GRID_STEP = 30
GRID_START = 120
WINDOWS = (180, 300)


def _load_json(path):
    if path.endswith(".gz"):
        with gzip.open(path, "rt") as fh:
            return json.load(fh)
    with open(path) as fh:
        return json.load(fh)


def full_summary_paths():
    paths = {}
    for f in sorted(glob.glob(os.path.join(RAW_SUMMARY, "*.json"))):
        paths[os.path.basename(f)[:-5]] = f
    for d in sorted(glob.glob(FWD_GLOB)):
        for f in sorted(glob.glob(os.path.join(d, "*"))):
            paths.setdefault(os.path.basename(f).split(".")[0], f)
    for f in sorted(glob.glob(os.path.join(CACHE_SUMMARY, "*"))):
        paths.setdefault(os.path.basename(f).split(".")[0], f)
    return paths


def slim_paths():
    return {os.path.basename(f)[:-5]: f for f in sorted(glob.glob(os.path.join(SLIM, "*.json")))}


def parse_clock(s):
    s = (s or "").strip()
    if not s:
        return None
    if ":" in s:
        parts = s.split(":")
        if len(parts) != 2:
            return None  # e.g. 'H:MM:SS' running clock in the All-Star game
        m, sec = parts
        return int(m) * 60 + float(sec)
    return float(s)


def period_len(p):
    return 720.0 if p <= 4 else 300.0


def period_start(p):
    return 720.0 * (p - 1) if p <= 4 else 2880.0 + 300.0 * (p - 5)


def elapsed_of(p, clock_rem):
    return period_start(p) + (period_len(p) - clock_rem)


class Game:
    pass


def load_full(eid, path):
    j = _load_json(path)
    comp = j["header"]["competitions"][0]
    g = Game()
    g.eid = str(eid)
    g.src = "full"
    g.path = path
    g.tip = comp["date"]
    g.season_type = (j["header"].get("season") or {}).get("type")
    home = [c for c in comp["competitors"] if c["homeAway"] == "home"][0]
    away = [c for c in comp["competitors"] if c["homeAway"] == "away"][0]
    g.home_id, g.away_id = str(home["team"]["id"]), str(away["team"]["id"])
    g.home_abbr = home["team"].get("abbreviation")
    g.away_abbr = away["team"].get("abbreviation")
    g.final_home, g.final_away = int(home["score"]), int(away["score"])
    g.starters = {"home": set(), "away": set()}
    side_of_team = {g.home_id: "home", g.away_id: "away"}
    for t in j.get("boxscore", {}).get("players", []):
        side = side_of_team.get(str(t["team"]["id"]))
        if side is None or not t.get("statistics"):
            continue
        for a in t["statistics"][0].get("athletes", []):
            if a.get("starter"):
                g.starters[side].add(str(a["athlete"]["id"]))
    plays = []
    for i, x in enumerate(j.get("plays", [])):
        p = int(x["period"]["number"])
        cr = parse_clock(x.get("clock", {}).get("displayValue"))
        if cr is None:
            continue
        tid = str((x.get("team") or {}).get("id", "")) or None
        coord = x.get("coordinate") or {}
        plays.append({
            "i": i, "p": p, "el": elapsed_of(p, cr),
            "type": x["type"]["text"], "text": x.get("text") or "",
            "h": int(x["homeScore"]), "a": int(x["awayScore"]),
            "team": side_of_team.get(tid),
            "ath": [str(q["athlete"]["id"]) for q in (x.get("participants") or []) if q.get("athlete")],
            "shoot": bool(x.get("shootingPlay")),
            "pa": x.get("pointsAttempted"),
            "cx": coord.get("x"), "cy": coord.get("y"),
            "wall": x.get("wallclock"),
        })
    g.plays = plays
    return g


_PF_STARTERS = None


def slim_starters():
    global _PF_STARTERS
    if _PF_STARTERS is None:
        pf = pickle.load(open(PLAYER_FEATURES, "rb"))
        pf = pf[pf["starter"] == True]  # noqa: E712
        d = defaultdict(lambda: defaultdict(set))
        for gid, pid, team in zip(pf["gid"].astype(str), pf["pid"].astype(str), pf["team"].astype(str)):
            d[gid][team].add(pid)
        _PF_STARTERS = d
    return _PF_STARTERS


def load_slim(eid, path):
    j = _load_json(path)
    g = Game()
    g.eid = str(eid)
    g.src = "slim"
    g.path = path
    g.tip = j["date"]
    g.season_type = None
    home = [c for c in j["competitors"] if c["homeAway"] == "home"][0]
    away = [c for c in j["competitors"] if c["homeAway"] == "away"][0]
    g.home_id, g.away_id = str(home["id"]), str(away["id"])
    g.home_abbr, g.away_abbr = home.get("abbr"), away.get("abbr")
    g.final_home, g.final_away = int(home["score"]), int(away["score"])
    side_of_team = {g.home_id: "home", g.away_id: "away"}
    st = slim_starters().get(g.eid, {})
    g.starters = {"home": set(st.get(g.home_abbr, set())), "away": set(st.get(g.away_abbr, set()))}
    plays = []
    for i, x in enumerate(j.get("plays", [])):
        p = int(x["p"])
        cr = parse_clock(x.get("c"))
        if cr is None:
            continue
        t = x.get("t") or ""
        txt = x.get("x") or ""
        tid = str(x.get("tm")) if x.get("tm") is not None else None
        m = re.search(r"(\d+)-foot", txt)
        is_shot = (("makes" in txt or "misses" in txt) and "free throw" not in txt)
        plays.append({
            "i": i, "p": p, "el": elapsed_of(p, cr),
            "type": t, "text": txt,
            "h": int(x["h"]), "a": int(x["a"]),
            "team": side_of_team.get(tid),
            "ath": [str(q) for q in (x.get("ath") or [])],
            "shoot": is_shot,
            "pa": (3 if "three point" in txt else 2) if is_shot else None,
            "cx": None, "cy": None,
            "dist": float(m.group(1)) if m else None,
            "wall": None,
        })
    g.plays = plays
    return g


def tip_dt(g):
    return datetime.fromisoformat(g.tip.replace("Z", "+00:00"))


def season_of(g):
    d = tip_dt(g)
    if d >= datetime(2026, 9, 1, tzinfo=timezone.utc):
        return "2026-27"
    if d >= datetime(2025, 9, 1, tzinfo=timezone.utc):
        return "2025-26"
    return "older"


def is_ft(pl):
    return pl["type"].startswith("Free Throw")


def is_fga(pl):
    return pl["shoot"] and not is_ft(pl) and "Goaltending" not in pl["type"]


def fga_made(pl):
    return "makes" in pl["text"]


def is_turnover(pl):
    t = pl["type"]
    if t == "Offensive Foul":
        return False
    return ("Turnover" in t) or t in ("Traveling",) or ("turnover" in pl["text"].lower() and "Foul" not in t)


def is_live_ball_tov(pl):
    return is_turnover(pl) and "steal" in pl["text"].lower()


TEAM_FOUL_TYPES = {"Personal Foul", "Shooting Foul", "Loose Ball Foul", "Personal Take Foul",
                   "Transition Take Foul", "Away from Play Foul", "Clear Path Foul",
                   "Flagrant Foul Type 1", "Flagrant Foul Type 2", "Double Personal Foul"}
PLAYER_FOUL_TYPES = TEAM_FOUL_TYPES | {"Offensive Foul", "Offensive Charge"}


def is_timeout(pl):
    return "Timeout" in pl["type"] and "Technical" not in pl["type"] and "Turnover" not in pl["type"]


def shot_zone(pl, src):
    three = (pl.get("pa") == 3) or ("three point" in pl["text"])
    if src == "full" and pl.get("cx") is not None and pl.get("cy") is not None:
        d = math.hypot(pl["cx"] - 25.0, pl["cy"] - 0.0)
    else:
        d = pl.get("dist")
    if three:
        return "three"
    if d is None:
        return "paint"
    if d <= 4:
        return "rim"
    if d <= 10:
        return "paint"
    return "mid"


def reconstruct(g):
    if hasattr(g, "lineup_after"):
        return g
    on = {"home": set(g.starters["home"]), "away": set(g.starters["away"])}
    issues = 0
    if len(on["home"]) != 5 or len(on["away"]) != 5:
        issues += 10
    votes = defaultdict(Counter)
    for pl in g.plays:
        if pl["team"] and "Jumpball" not in pl["type"] and pl["type"] != "Jump Ball":
            for a in pl["ath"]:
                votes[a][pl["team"]] += 1
    team_of = {a: c.most_common(1)[0][0] for a, c in votes.items()}
    after = []
    stint_start = {}
    for side in ("home", "away"):
        for a in on[side]:
            stint_start[a] = 0.0
    for pl in g.plays:
        if pl["type"] == "Substitution" and len(pl["ath"]) == 2:
            pin, pout = pl["ath"][0], pl["ath"][1]
            side = pl["team"] or team_of.get(pout) or team_of.get(pin)
            if side in ("home", "away"):
                if pout not in on[side] or pin in on[side]:
                    issues += 1
                on[side].discard(pout)
                on[side].add(pin)
                stint_start[pin] = pl["el"]
        after.append((frozenset(on["home"]), frozenset(on["away"]), dict(stint_start)))
    bad_final = (len(after[-1][0]) != 5 or len(after[-1][1]) != 5) if after else True
    g.lineup_after = after
    g.team_of = team_of
    g.lineup_issues = issues
    g.lineup_ok = (issues == 0) and not bad_final
    return g


def build_game_rows(g, zone_xp):
    """Decision states on a 30 s game-clock grid. Features use only plays with elapsed <= t.
    Targets use only plays with elapsed > t, regulation only."""
    reconstruct(g)
    plays = g.plays
    if not plays:
        return []
    n = len(plays)
    els = np.array([pl["el"] for pl in plays])
    end_el = 2880.0
    rows = []
    t = GRID_START
    while t <= 2880 - 60:
        k = int(np.searchsorted(els, t, side="right")) - 1
        if k < 0:
            t += GRID_STEP
            continue
        per = min(4, 1 + int(t // 720))
        hs, as_ = plays[k]["h"], plays[k]["a"]
        on_h, on_a, stint_start = g.lineup_after[k]

        pf = Counter()
        team_fouls_period = Counter()
        team_fouls_last2 = Counter()
        live_tov = {"home": [], "away": []}
        dead_tov = {"home": [], "away": []}
        shots = {"home": [], "away": []}
        last_timeout = None
        last_dead = None
        last_sub = {"home": None, "away": None}
        poss = None
        for i in range(k + 1):
            pl = plays[i]
            ty = pl["type"]
            side = pl["team"]
            if ty in PLAYER_FOUL_TYPES and pl["ath"] and ty != "Double Personal Foul":
                pf[pl["ath"][0]] += 1
            if ty in TEAM_FOUL_TYPES and side:
                team_fouls_period[(side, pl["p"])] += 1
                rem_p = period_start(pl["p"]) + period_len(pl["p"]) - pl["el"]
                if pl["p"] == per and rem_p <= 120:
                    team_fouls_last2[side] += 1
            if is_turnover(pl) and side:
                other = "away" if side == "home" else "home"
                if is_live_ball_tov(pl):
                    live_tov[side].append(pl["el"])
                else:
                    dead_tov[side].append(pl["el"])
                    last_dead = pl["el"]
                poss = other
            if is_fga(pl) and side:
                z = shot_zone(pl, g.src)
                xp = zone_xp.get(z, 1.0)
                pts = (pl["pa"] or (3 if z == "three" else 2)) if fga_made(pl) else 0
                shots[side].append((pl["el"], xp, pts))
                if fga_made(pl):
                    poss = "away" if side == "home" else "home"
                elif "blocks" in pl["text"]:
                    pass
            if ty == "Defensive Rebound" and side:
                poss = side
            if ty == "Offensive Rebound" and side:
                poss = side
            if is_ft(pl) and side:
                if "makes" in pl["text"] and (ty.endswith("1 of 1") or ty.endswith("2 of 2") or ty.endswith("3 of 3")):
                    poss = "away" if side == "home" else "home"
            if is_timeout(pl):
                last_timeout = pl["el"]
                last_dead = pl["el"]
            if ty == "Substitution" and side:
                last_sub[side] = pl["el"]
            if ty == "End Period" or "Foul" in ty:
                last_dead = pl["el"]
        tf_h = team_fouls_period[("home", per)]
        tf_a = team_fouls_period[("away", per)]
        clock_in_per = period_start(per) + period_len(per) - t
        # bonus for the offense when the DEFENSE has >= 5 team fouls in the period,
        # or >= 2 team fouls in the last 2:00 of the period (approximation of the NBA rule)
        home_in_penalty = tf_h >= 5 or (clock_in_per <= 120 and team_fouls_last2["home"] >= 2)
        away_in_penalty = tf_a >= 5 or (clock_in_per <= 120 and team_fouls_last2["away"] >= 2)

        j0 = int(np.searchsorted(els, t - 120, side="right")) - 1
        m_now = hs - as_
        m_prev = (plays[j0]["h"] - plays[j0]["a"]) if j0 >= 0 else 0
        j1 = int(np.searchsorted(els, t - 300, side="right")) - 1
        m_prev300 = (plays[j1]["h"] - plays[j1]["a"]) if j1 >= 0 else 0

        fut = []
        for i in range(k + 1, n):
            if plays[i]["p"] > 4:
                break
            if plays[i]["el"] > t:
                fut.append(plays[i])
        targets = {}
        for W in WINDOWS:
            censored = (t + W) > end_el
            seq = [(pl["h"] - hs, pl["a"] - as_) for pl in fut if pl["el"] <= t + W]
            for side in ("home", "away"):
                sw = [(dh - da) if side == "home" else (da - dh) for dh, da in seq]
                mx = max(sw) if sw else 0
                b100 = any(((dh >= 10 and da == 0) if side == "home" else (da >= 10 and dh == 0)) for dh, da in seq)
                b122 = any(((dh >= 12 and da <= 2) if side == "home" else (da >= 12 and dh <= 2)) for dh, da in seq)
                targets[(side, W)] = {"max_swing": mx, "run8": int(mx >= 8), "run10": int(mx >= 10),
                                      "burst100": int(b100), "burst122": int(b122), "censored": int(censored)}
            targets[("total", W)] = (seq[-1][0] + seq[-1][1]) if seq else 0

        for side in ("home", "away"):
            opp = "away" if side == "home" else "home"
            on_s = on_h if side == "home" else on_a
            on_o = on_a if side == "home" else on_h
            margin_team = (hs - as_) if side == "home" else (as_ - hs)
            recent120 = (m_now - m_prev) if side == "home" else -(m_now - m_prev)
            recent300 = (m_now - m_prev300) if side == "home" else -(m_now - m_prev300)
            ocf = [pf[a] for a in on_s]
            oco = [pf[a] for a in on_o]
            thr = 2 if per == 1 else 3 if per == 2 else 4 if per == 3 else 5
            stint_lens = [t - stint_start.get(a, 0.0) for a in on_s]
            opp_stint_lens = [t - stint_start.get(a, 0.0) for a in on_o]

            def cnt(lst, w):
                return sum(1 for e in lst if e > t - w)

            def shot_lag(s, w):
                xs = [z for z in shots[s] if z[0] > t - w]
                if not xs:
                    return 0.0, 0
                return float(sum(z[1] - z[2] for z in xs)), len(xs)

            lag_s, nsh_s = shot_lag(side, 180)
            lag_o, nsh_o = shot_lag(opp, 180)
            side_penalty = home_in_penalty if side == "home" else away_in_penalty
            opp_penalty = away_in_penalty if side == "home" else home_in_penalty
            row = {
                "eid": g.eid, "src": g.src, "season": season_of(g), "tip": g.tip, "side": side,
                "t": t, "period": per, "sec_left_game": 2880 - t, "sec_left_period": clock_in_per,
                "home_score": hs, "away_score": as_,
                "margin_team": margin_team, "total_so_far": hs + as_,
                "poss_team": (0 if poss is None else (1 if poss == side else -1)),
                "recent_margin_120": recent120, "recent_margin_300": recent300,
                "starters_on": len(on_s & g.starters[side]), "opp_starters_on": len(on_o & g.starters[opp]),
                "lineup_on": tuple(sorted(on_s)), "opp_lineup_on": tuple(sorted(on_o)),
                "secs_since_sub": (t - last_sub[side]) if last_sub[side] is not None else t,
                "opp_secs_since_sub": (t - last_sub[opp]) if last_sub[opp] is not None else t,
                "max_pf_on": max(ocf) if ocf else 0,
                "n_trouble_on": sum(1 for f in ocf if f >= thr),
                "opp_n_trouble_on": sum(1 for f in oco if f >= thr),
                "team_fouls_period": tf_h if side == "home" else tf_a,
                "opp_team_fouls_period": tf_a if side == "home" else tf_h,
                "team_in_bonus": int(opp_penalty),
                "opp_in_bonus": int(side_penalty),
                "live_tov_120": cnt(live_tov[side], 120), "opp_live_tov_120": cnt(live_tov[opp], 120),
                "live_tov_300": cnt(live_tov[side], 300), "opp_live_tov_300": cnt(live_tov[opp], 300),
                "dead_tov_300": cnt(dead_tov[side], 300), "opp_dead_tov_300": cnt(dead_tov[opp], 300),
                "shot_lag_180": lag_s, "opp_shot_lag_180": lag_o, "fga_180": nsh_s, "opp_fga_180": nsh_o,
                "mean_stint": float(np.mean(stint_lens)) if stint_lens else 0.0,
                "max_stint": float(np.max(stint_lens)) if stint_lens else 0.0,
                "opp_mean_stint": float(np.mean(opp_stint_lens)) if opp_stint_lens else 0.0,
                "secs_since_timeout": (t - last_timeout) if last_timeout is not None else t,
                "secs_since_dead": (t - last_dead) if last_dead is not None else t,
                "lineup_ok": int(g.lineup_ok),
            }
            for W in WINDOWS:
                tg = targets[(side, W)]
                row["run8_%d" % W] = tg["run8"]
                row["run10_%d" % W] = tg["run10"]
                row["burst100_%d" % W] = tg["burst100"]
                row["burst122_%d" % W] = tg["burst122"]
                row["max_swing_%d" % W] = tg["max_swing"]
                row["censored_%d" % W] = tg["censored"]
                row["pts_window_%d" % W] = targets[("total", W)]
            rows.append(row)
        t += GRID_STEP
    return rows


def fit_zone_xp(games):
    agg = defaultdict(lambda: [0, 0])
    for g in games:
        for pl in g.plays:
            if is_fga(pl) and pl["team"]:
                z = shot_zone(pl, g.src)
                agg[z][1] += 1
                if fga_made(pl):
                    agg[z][0] += pl["pa"] or (3 if z == "three" else 2)
    return ({z: (v[0] / v[1] if v[1] else 1.0) for z, v in agg.items()},
            {z: v[1] for z, v in agg.items()})


def player_oncourt_ratings(games_sorted):
    """Prior-games-only shrunk on-court plus/minus per 48 min, and team prior average margin (last 20)."""
    cum_pm = defaultdict(float)
    cum_sec = defaultdict(float)
    team_hist = defaultdict(list)
    out, team_prior = {}, {}
    K_SEC = 48 * 60 * 20
    for g in games_sorted:
        reconstruct(g)
        players = set(g.team_of) | set(g.starters["home"]) | set(g.starters["away"])
        out[g.eid] = {a: (cum_pm[a] / (cum_sec[a] + K_SEC)) * 48 * 60 for a in players}
        team_prior[g.eid] = {s: (float(np.mean(team_hist[ab][-20:])) if team_hist[ab] else 0.0)
                             for s, ab in (("home", g.home_abbr), ("away", g.away_abbr))}
        prev_el, prev_margin = 0.0, 0
        prev_on = (frozenset(g.starters["home"]), frozenset(g.starters["away"]))
        for idx, pl in enumerate(g.plays):
            if pl["p"] > 4:
                break
            el = min(pl["el"], 2880.0)
            dt = max(0.0, el - prev_el)
            m = pl["h"] - pl["a"]
            dm = m - prev_margin
            for a in prev_on[0]:
                cum_pm[a] += dm
                cum_sec[a] += dt
            for a in prev_on[1]:
                cum_pm[a] -= dm
                cum_sec[a] += dt
            on_h, on_a, _ = g.lineup_after[idx]
            prev_el, prev_margin, prev_on = el, m, (on_h, on_a)
        dt = max(0.0, 2880.0 - prev_el)
        for a in prev_on[0]:
            cum_sec[a] += dt
        for a in prev_on[1]:
            cum_sec[a] += dt
        team_hist[g.home_abbr].append(g.final_home - g.final_away)
        team_hist[g.away_abbr].append(g.final_away - g.final_home)
    return out, team_prior


def load_all(verbose=True):
    games = []
    full = full_summary_paths()
    slim = slim_paths()
    fails = []
    for eid, p in slim.items():
        if eid in full:
            continue
        try:
            games.append(load_slim(eid, p))
        except Exception as e:
            fails.append(("slim", eid, repr(e)))
    for eid, p in full.items():
        try:
            games.append(load_full(eid, p))
        except Exception as e:
            fails.append(("full", eid, repr(e)))
    NBA_ABBRS_EXCLUDE = {"STARS", "STRIPES", "WORLD", "USA", "WORLD", "OGs", "RISING"}
    exhibition = [g.eid for g in games if (g.home_abbr in NBA_ABBRS_EXCLUDE or g.away_abbr in NBA_ABBRS_EXCLUDE)]
    games = [g for g in games if g.eid not in set(exhibition)]
    games = [g for g in games if g.season_type in (None, 2)]
    if verbose:
        print("excluded exhibition/all-star games", len(exhibition), sorted(exhibition))
    games.sort(key=tip_dt)
    if verbose:
        print("loaded games", len(games), dict(Counter((season_of(g), g.src) for g in games)), "load failures", fails[:5], len(fails))
    return games


def assign_split(g):
    d = tip_dt(g)
    s = season_of(g)
    if s == "2025-26":
        return "train" if d < datetime(2026, 2, 1, tzinfo=timezone.utc) else "valid"
    if s == "2026-27":
        pt = d.timestamp() - 8 * 3600
        return "oos1" if pt < datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp() else "stage2"
    return "other"


def rest_flags(games):
    last, out = {}, {}
    for g in games:
        d = tip_dt(g).timestamp()
        for ab in (g.home_abbr, g.away_abbr):
            prev = last.get(ab)
            out[(g.eid, ab)] = int(prev is not None and (d - prev) <= 30 * 3600)
            last[ab] = d
    return out


def build_dataset(games, zone_xp, ratings, team_prior, rest_map):
    rows = []
    for g in games:
        rs = build_game_rows(g, zone_xp)
        rt = ratings.get(g.eid, {})
        tp = team_prior.get(g.eid, {"home": 0.0, "away": 0.0})
        split = assign_split(g)
        for r in rs:
            side = r["side"]
            opp = "away" if side == "home" else "home"
            ls = [rt.get(a, 0.0) for a in r["lineup_on"]]
            lo = [rt.get(a, 0.0) for a in r["opp_lineup_on"]]
            r["lineup_rating"] = float(np.mean(ls)) if ls else 0.0
            r["opp_lineup_rating"] = float(np.mean(lo)) if lo else 0.0
            r["lineup_rating_diff"] = r["lineup_rating"] - r["opp_lineup_rating"]
            r["pregame_margin_prior"] = tp[side] - tp[opp]
            ab_s = g.home_abbr if side == "home" else g.away_abbr
            ab_o = g.away_abbr if side == "home" else g.home_abbr
            r["b2b"] = rest_map.get((g.eid, ab_s), 0)
            r["opp_b2b"] = rest_map.get((g.eid, ab_o), 0)
            r["split"] = split
            r["lineup_on"] = "|".join(r["lineup_on"])
            r["opp_lineup_on"] = "|".join(r["opp_lineup_on"])
            rows.append(r)
    return pd.DataFrame(rows)


BASE = ["margin_team", "sec_left_game", "period", "poss_team", "recent_margin_120", "recent_margin_300",
        "pregame_margin_prior", "total_so_far"]
FAMS = {
    "F1_lineup": ["lineup_rating_diff", "lineup_rating", "opp_lineup_rating", "starters_on", "opp_starters_on",
                  "secs_since_sub", "opp_secs_since_sub"],
    "F2_fouls_bonus": ["max_pf_on", "n_trouble_on", "opp_n_trouble_on", "team_fouls_period", "opp_team_fouls_period",
                       "team_in_bonus", "opp_in_bonus"],
    "F3_turnovers": ["live_tov_120", "opp_live_tov_120", "live_tov_300", "opp_live_tov_300", "dead_tov_300", "opp_dead_tov_300"],
    "F4_shot_lag": ["shot_lag_180", "opp_shot_lag_180", "fga_180", "opp_fga_180"],
    "F5_fatigue": ["mean_stint", "max_stint", "opp_mean_stint", "secs_since_timeout", "secs_since_dead", "b2b", "opp_b2b"],
}
TARGETS = ["%s_%d" % (k, W) for W in WINDOWS for k in ("run8", "run10", "burst100", "burst122")]


def design(df, cols, mu=None, sd=None):
    X = df[cols].astype(float).to_numpy()
    if mu is None:
        mu = X.mean(0)
        sd = X.std(0) + 1e-9
    return (X - mu) / sd, mu, sd


def fit_logit(df, cols, y):
    from sklearn.linear_model import LogisticRegression
    X, mu, sd = design(df, cols)
    m = LogisticRegression(C=1.0, max_iter=3000)
    m.fit(X, y)
    return m, mu, sd


def predict(model, df, cols, mu, sd):
    X, _, _ = design(df, cols, mu, sd)
    return model.predict_proba(X)[:, 1]


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def clustered_ci(eids, d, n_boot=1000, seed=7, alpha=0.10):
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(eids, return_inverse=True)
    sums = np.bincount(inv, weights=d)
    cnts = np.bincount(inv)
    G = len(uniq)
    stats = np.empty(n_boot)
    for b in range(n_boot):
        idx = rng.integers(0, G, G)
        stats[b] = sums[idx].sum() / cnts[idx].sum()
    lo, hi = np.quantile(stats, [alpha / 2, 1 - alpha / 2])
    return float(np.mean(d)), float(lo), float(hi), int(G)


def evaluate(df_tr, df_te, target, n_boot=1000):
    from sklearn.metrics import roc_auc_score
    y_tr = df_tr[target].to_numpy()
    y_te = df_te[target].to_numpy()
    allf = BASE + [c for cols in FAMS.values() for c in cols]
    models = {"baseline": BASE}
    for f, cols in FAMS.items():
        models["baseline+" + f] = BASE + cols
    models["baseline+ALL"] = allf
    for f, cols in FAMS.items():
        models["ALL_minus_" + f] = [c for c in allf if c not in cols]
    preds = {}
    for name, cols in models.items():
        m, mu, sd = fit_logit(df_tr, cols, y_tr)
        preds[name] = predict(m, df_te, cols, mu, sd)
    pb = preds["baseline"]
    eids = df_te["eid"].to_numpy()
    pbc = np.clip(pb, 1e-6, 1 - 1e-6)
    res = {}
    for name, p in preds.items():
        d_b = (p - y_te) ** 2 - (pb - y_te) ** 2
        pc = np.clip(p, 1e-6, 1 - 1e-6)
        d_l = -(y_te * np.log(pc) + (1 - y_te) * np.log(1 - pc)) + (y_te * np.log(pbc) + (1 - y_te) * np.log(1 - pbc))
        mb, lo, hi, G = clustered_ci(eids, d_b, n_boot=n_boot)
        ml, llo, lhi, _ = clustered_ci(eids, d_l, n_boot=n_boot)
        res[name] = {
            "brier": brier(p, y_te), "logloss": logloss(p, y_te),
            "auroc": float(roc_auc_score(y_te, p)) if len(set(y_te.tolist())) > 1 else None,
            "d_brier_vs_baseline": mb, "d_brier_ci90": [lo, hi],
            "d_logloss_vs_baseline": ml, "d_logloss_ci90": [llo, lhi],
            "mean_pred": float(p.mean()),
        }
    res["_meta"] = {"n_test_rows": int(len(df_te)), "n_test_games": int(df_te["eid"].nunique()),
                    "base_rate": float(y_te.mean()), "baseline_brier": brier(pb, y_te),
                    "baseline_auroc": float(roc_auc_score(y_te, pb)) if len(set(y_te.tolist())) > 1 else None}
    return res, preds


def audit():
    full = full_summary_paths()
    slim = slim_paths()
    out = {"full_union": len(full), "slim": len(slim), "slim_overlap_full": len(set(slim) & set(full))}
    c = Counter()
    for eid, p in full.items():
        c[_load_json(p)["header"]["competitions"][0]["date"][:7]] += 1
    out["full_by_month"] = dict(sorted(c.items()))
    c = Counter()
    for eid, p in slim.items():
        c[_load_json(p)["date"][:7]] += 1
    out["slim_by_month"] = dict(sorted(c.items()))
    print(json.dumps(out, indent=1))
    return out


def dry_run(n):
    t0 = time.time()
    games = load_all()
    idx = np.linspace(0, len(games) - 1, n).astype(int)
    sample = [games[i] for i in idx]
    zone_xp, zn = fit_zone_xp([g for g in games if assign_split(g) == "train"])
    print("zone xp (train split)", {k: round(v, 3) for k, v in zone_xp.items()}, zn)
    ratings, tp = player_oncourt_ratings(games)
    rest = rest_flags(games)
    ok = 0
    for g in sample:
        df1 = pd.DataFrame(build_game_rows(g, zone_xp))
        ok += 1
        print("%s %s %s %s@%s tip %s final %s-%s plays %d lineup_ok %s issues %d rows %d run8_300 %.3f run8_180 %.3f burst100_300 %.3f burst122_300 %.3f split %s" % (
            g.eid, g.src, season_of(g), g.away_abbr, g.home_abbr, g.tip, g.final_away, g.final_home, len(g.plays),
            g.lineup_ok, g.lineup_issues, len(df1), df1["run8_300"].mean(), df1["run8_180"].mean(),
            df1["burst100_300"].mean(), df1["burst122_300"].mean(), assign_split(g)))
    df = build_dataset(sample, zone_xp, ratings, tp, rest)
    print("dry-run rows", len(df), "games parsed", ok, "/", len(sample), "elapsed %.1fs" % (time.time() - t0))
    cols = BASE + [c for v in FAMS.values() for c in v]
    print("NaN counts:", {c: int(df[c].isna().sum()) for c in cols if df[c].isna().any()})
    print(df[cols].describe().T[["mean", "std", "min", "max"]].round(3).to_string())
    return df


def full_run(n_boot=1000):
    t0 = time.time()
    games = load_all()
    train_games = [g for g in games if assign_split(g) == "train"]
    zone_xp, zn = fit_zone_xp(train_games)
    print("zone xp (train)", {k: round(v, 3) for k, v in zone_xp.items()}, zn, "%.1fs" % (time.time() - t0))
    ratings, tp = player_oncourt_ratings(games)
    rest = rest_flags(games)
    df = build_dataset(games, zone_xp, ratings, tp, rest)
    print("dataset rows", len(df), "games", df.eid.nunique(), "build %.1fs" % (time.time() - t0))
    os.makedirs(HERE, exist_ok=True)
    df.to_parquet(os.path.join(HERE, "phase1_rows.parquet"), index=False)
    summary = {"splits": {}, "zone_xp_train": zone_xp, "results": {}, "lineup_quality": {}}
    for s in ("train", "valid", "oos1", "stage2"):
        sub = df[df.split == s]
        summary["splits"][s] = {"games": int(sub.eid.nunique()), "rows": int(len(sub)),
                                "lineup_ok_games": int(sub.groupby("eid")["lineup_ok"].first().sum()) if len(sub) else 0,
                                "tip_min": sub.tip.min() if len(sub) else None, "tip_max": sub.tip.max() if len(sub) else None}
        if len(sub):
            for tg in TARGETS:
                summary["splits"][s]["rate_" + tg] = float(sub[tg].mean())
    print(json.dumps(summary["splits"], indent=1))
    tr = df[df.split == "train"]
    va = df[df.split == "valid"]
    oos = df[df.split == "oos1"]
    s2 = df[df.split == "stage2"]
    trva = pd.concat([tr, va])
    pred_frames = []
    for target in TARGETS:
        r_valid, _ = evaluate(tr, va, target, n_boot=n_boot)
        r_oos, p_oos = evaluate(trva, oos, target, n_boot=n_boot)
        r_s2, p_s2 = evaluate(trva, s2, target, n_boot=n_boot)
        summary["results"][target] = {"valid": r_valid, "oos1": r_oos, "stage2_pbp_only": r_s2}
        for nm, sub, pp in (("oos1", oos, p_oos), ("stage2", s2, p_s2)):
            f = sub[["eid", "side", "t", "split", target]].copy()
            f["target"] = target
            f["y"] = f[target]
            f["p_baseline"] = pp["baseline"]
            f["p_all"] = pp["baseline+ALL"]
            pred_frames.append(f.drop(columns=[target]))
        m = r_oos["baseline+ALL"]
        print("%s: valid base_rate %.4f | OOS1 n=%d g=%d base_rate %.4f baseBrier %.5f ALL dB %+.5f [%+.5f,%+.5f] AUROC base %.4f ALL %.4f" % (
            target, r_valid["_meta"]["base_rate"], r_oos["_meta"]["n_test_rows"], r_oos["_meta"]["n_test_games"],
            r_oos["_meta"]["base_rate"], r_oos["_meta"]["baseline_brier"], m["d_brier_vs_baseline"],
            m["d_brier_ci90"][0], m["d_brier_ci90"][1], r_oos["_meta"]["baseline_auroc"], m["auroc"]))
    pd.concat(pred_frames).to_parquet(os.path.join(HERE, "phase1_oos_predictions.parquet"), index=False)
    summary["runtime_s"] = time.time() - t0
    with open(os.path.join(HERE, "phase1_stage1_results.json"), "w") as fh:
        json.dump(summary, fh, indent=1, default=str)
    print("done %.1fs" % (time.time() - t0))
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--dry-run", type=int, default=0)
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--boot", type=int, default=1000)
    a = ap.parse_args()
    if a.audit:
        audit()
    if a.dry_run:
        dry_run(a.dry_run)
    if a.full:
        full_run(a.boot)


if __name__ == "__main__":
    main()
