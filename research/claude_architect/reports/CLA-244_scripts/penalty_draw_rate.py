#!/usr/bin/env python3
"""CLA-244 prototype: NHL team and player penalty-drawing rate (catalog row NHL-06).

STATUS: this file was NOT executed in the research runner (python3 is refused
there). The logic was run as inline jq (the stage_*.jq files beside this file);
this module is a line-for-line port. Run `python3 penalty_draw_rate.py --selftest`
first: it replays the fixtures in tests/ and must reproduce the jq outputs
(tests/out_stage_*.jsonl) within 1e-9.

Shadow only. Nothing here changes a probability, a gate decision or a stake.
Reads JSON files only. Never opens a database, never calls the network.

Stages
  a1  NHL api-web play-by-play game  -> penalty table row (src "nhl_pbp")
  a2  ESPN summary                    -> penalty table row (src "espn"), fallback
  box NHL boxscore                    -> skater rows (ice time, points, PIM)
  b   chronological pass              -> as-of rows + state (cutoff = slate date)
  c   state + slate                   -> shadow rows (game / player / leg)
  d   graded legs                     -> post-mortem rows with tags
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from datetime import datetime, timedelta, timezone

SCHEMA = "cla244.nhl06.v1"
LEG_SCHEMA = "cla244.nhl06.leg.v1"
PM_SCHEMA = "cla244.nhl06.pm.v1"
FEED = "NHL-06"

PRIOR_LO = 3.0                 # league chances per team-game until 40 team-games
PRIOR_LDR = 0.000147           # league penalties drawn per skater-second (prior)
PRIOR_LTK = 0.000155           # league penalties taken per skater-second (prior)
MIN_LEAGUE_TEAM_GAMES = 40
MIN_LEAGUE_TOI = 2000000
TEAM_SHRINK_GAMES = 10
PLAYER_SHRINK_SEC = 12000      # CLA-154 parity fields dr60 / tk60
PLAYER_SHRINK_SEC_CAL = 48000  # calibrated fields; chosen on dates before 2026-11-28
ROLL_GAMES = 150               # rolling league level (games)
ROLL_MIN = 60
MIN_TEAM_GAMES = 8
MIN_PLAYER_GAMES = 10
IDX_HIGH = 1.08
IDX_LOW = 0.93
UTC_SHIFT_SEC = 28800          # ESPN start time (UTC) -> North American game date
ESPN_ABBR = {"SJ": "SJS", "TB": "TBL", "NJ": "NJD", "LA": "LAK"}


# ---------------------------------------------------------------- helpers

def jround(x):
    """jq round(): half away from zero (Python round() is half-to-even)."""
    if x >= 0:
        return math.floor(x + 0.5)
    return -math.floor(-x + 0.5)


def r4(x):
    return jround(x * 10000) / 10000


def mmss(s):
    a, b = s.split(":")
    return int(a) * 60 + int(b)


def letters(s):
    """ASCII lower-case letters only (jq: ascii_downcase | gsub("[^a-z]"; ""))."""
    out = []
    for ch in s:
        if "A" <= ch <= "Z":
            ch = chr(ord(ch) + 32)
        if "a" <= ch <= "z":
            out.append(ch)
    return "".join(out)


def name_key_initial(full_name):
    """'Macklin Celebrini' -> 'mcelebrini' (matches the NHL box 'M. Celebrini')."""
    w = full_name.split(" ")
    return letters(w[0][0:1] + "".join(w[1:]))


def other_side(s):
    return "a" if s == "h" else "h"


def nhl_units(type_code, desc_key, duration):
    """Power-play chance units of one NHL api-web penalty."""
    if desc_key == "fighting":
        return 0
    if type_code == "MIN":
        return duration / 2          # double minor = 2
    if type_code == "BEN":
        return 1
    if type_code in ("MAJ", "MAT"):
        return 1
    return 0                         # misconduct, game misconduct, penalty shot


def espn_units(penalty_type, text):
    """Power-play chance units of one ESPN penalty play."""
    if text == "Fighting":
        return 0
    if penalty_type == "Minor":
        return 1
    if penalty_type == "Double Minor":
        return 2
    if penalty_type == "Bench":
        return 1
    if penalty_type == "Major":
        return 1
    return 0                         # Misconduct, Game, PS


def net_chances(P):
    """Group penalties by second of game time; return (home chances, away chances)
    and set the coincidental flag c on every penalty in place."""
    groups = {}
    for e in P:
        g = groups.setdefault(e["t"], {"uh": 0, "ua": 0})
        if e["sd"] == "h":
            g["uh"] += e["u"]
        else:
            g["ua"] += e["u"]
    ppo_h = 0
    ppo_a = 0
    for g in groups.values():
        if g["ua"] > g["uh"]:
            ppo_h += g["ua"] - g["uh"]
        if g["uh"] > g["ua"]:
            ppo_a += g["uh"] - g["ua"]
    for e in P:
        g = groups[e["t"]]
        e["c"] = 1 if (g["uh"] > 0 and g["ua"] > 0) else 0
    return ppo_h, ppo_a


# ---------------------------------------------------------------- stage A

def stage_a1(game):
    """NHL api-web play-by-play -> penalty table row."""
    hid = game["homeTeam"]["id"]
    pl = [p for p in game.get("plays", []) if p["periodDescriptor"]["periodType"] != "SO"]

    def tm(p):
        return (p["periodDescriptor"]["number"] - 1) * 1200 + mmss(p["timeInPeriod"])

    pp_h = 0
    pp_a = 0
    for i in range(len(pl) - 1):
        c = pl[i].get("situationCode") or "1551"
        dt = tm(pl[i + 1]) - tm(pl[i])
        if dt > 0 and c[0:1] == "1" and c[3:4] == "1":
            if int(c[2:3]) > int(c[1:2]):
                pp_h += dt
            elif int(c[1:2]) > int(c[2:3]):
                pp_a += dt
    P = []
    for e in pl:
        if e.get("typeDescKey") != "penalty":
            continue
        d = e.get("details") or {}
        row = {
            "t": tm(e),
            "sd": "h" if d.get("eventOwnerTeamId") == hid else "a",
            "ty": d.get("typeCode"),
            "k": d.get("descKey"),
            "dur": d.get("duration") or 0,
            "cb": d.get("committedByPlayerId"),
            "db": d.get("drawnByPlayerId"),
        }
        row["u"] = nhl_units(row["ty"], row["k"], row["dur"])
        P.append(row)
    ppo_h, ppo_a = net_chances(P)
    return {
        "gid": game["id"], "src": "nhl_pbp", "d": game["gameDate"],
        "h": game["homeTeam"]["abbrev"], "a": game["awayTeam"]["abbrev"],
        "hg": game["homeTeam"].get("score"), "ag": game["awayTeam"].get("score"),
        "np": max(p["periodDescriptor"]["number"] for p in pl),
        "pp_h": pp_h, "pp_a": pp_a, "ppo_h": ppo_h, "ppo_a": ppo_a,
        "off_h": None, "off_a": None, "P": P,
    }


def stage_a2(summ):
    """ESPN summary -> penalty table row, or None if the game is not final."""
    c = summ["header"]["competitions"][0]
    if c["status"]["type"]["name"] != "STATUS_FINAL":
        return None
    H = [x for x in c["competitors"] if x["homeAway"] == "home"][0]
    A = [x for x in c["competitors"] if x["homeAway"] == "away"][0]
    off = {}
    for t in summ["boxscore"]["teams"]:
        vals = [int(s["displayValue"]) for s in t.get("statistics", [])
                if s.get("name") == "powerPlayOpportunities"]
        off[t["team"]["id"]] = vals[0] if vals else None
    plays = summ.get("plays", [])
    P = []
    for p in plays:
        ty = p.get("type") or {}
        if ty.get("penaltyType") is None or p["period"]["number"] > 4:
            continue
        parts = p.get("participants") or []

        def nm(i, parts=parts):
            if i < len(parts):
                n = (parts[i].get("athlete") or {}).get("displayName")
                return name_key_initial(n) if n else None
            return None

        row = {
            "t": (p["period"]["number"] - 1) * 1200 + mmss(p["clock"]["displayValue"]),
            "sd": "h" if (p.get("team") or {}).get("id") == H["team"]["id"] else "a",
            "ty": ty["penaltyType"],
            "k": ty.get("text"),
            "dur": int(ty.get("penaltyMinutes") or "0"),
            "cbn": nm(0),
            "dbn": nm(1),
        }
        row["u"] = espn_units(row["ty"], row["k"])
        P.append(row)
    ppo_h, ppo_a = net_chances(P)
    start = datetime.strptime(c["date"][0:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    d = (start - timedelta(seconds=UTC_SHIFT_SEC)).strftime("%Y-%m-%d")
    hab = H["team"]["abbreviation"]
    aab = A["team"]["abbreviation"]
    return {
        "gid": None, "eid": summ["header"]["id"], "src": "espn", "d": d,
        "h": ESPN_ABBR.get(hab, hab), "a": ESPN_ABBR.get(aab, aab),
        "hg": int(H["score"]), "ag": int(A["score"]),
        "np": min(4, max(p["period"]["number"] for p in plays)),
        "pp_h": None, "pp_a": None, "ppo_h": ppo_h, "ppo_a": ppo_a,
        "off_h": off.get(H["team"]["id"]), "off_a": off.get(A["team"]["id"]), "P": P,
    }


def stage_box(box):
    """NHL boxscore -> skater rows."""
    def rows(lst, s):
        return [{
            "id": p["playerId"], "s": s, "nm": p["name"]["default"],
            "nk": letters(p["name"]["default"]), "toi": mmss(p["toi"]),
            "g": p.get("goals"), "a": p.get("assists"), "sog": p.get("sog"),
            "pim": p.get("pim"), "ppg": p.get("powerPlayGoals"), "pos": p.get("position"),
        } for p in lst]

    pg = box["playerByGameStats"]
    B = (rows(pg["homeTeam"]["forwards"] + pg["homeTeam"]["defense"], "h")
         + rows(pg["awayTeam"]["forwards"] + pg["awayTeam"]["defense"], "a"))
    return {
        "gid": box["id"], "src": "box", "d": box["gameDate"],
        "h": box["homeTeam"]["abbrev"], "a": box["awayTeam"]["abbrev"],
        "hg": box["homeTeam"].get("score"), "ag": box["awayTeam"].get("score"), "B": B,
    }


# ---------------------------------------------------------------- stage B

def _league(st):
    L = st["LG"]
    lo = (L["ppo"] / L["tg"]) if L["tg"] >= MIN_LEAGUE_TEAM_GAMES else PRIOR_LO
    rq = st["RQ"]
    lor = (sum(rq) / (2 * len(rq))) if len(rq) >= ROLL_MIN else lo
    ldr = (L["dr"] / L["toi"]) if L["toi"] >= MIN_LEAGUE_TOI else PRIOR_LDR
    ltk = (L["tk"] / L["toi"]) if L["toi"] >= MIN_LEAGUE_TOI else PRIOR_LTK
    return lo, lor, ldr, ltk


def _team_feat(T, t, lo):
    x = T.get(t) or {"n": 0, "dr": 0, "tk": 0}
    return {
        "n": x["n"],
        "dr": (x["dr"] + TEAM_SHRINK_GAMES * lo) / (x["n"] + TEAM_SHRINK_GAMES),
        "tk": (x["tk"] + TEAM_SHRINK_GAMES * lo) / (x["n"] + TEAM_SHRINK_GAMES),
    }


def build_state(pen_rows, box_rows, cutoff):
    """One chronological pass. Every game with date < cutoff is used.

    Returns (rows, state). rows are as-of game rows (k "g") and skater rows
    (k "p"): features use games dated strictly before the row's date. All games
    of one date are emitted from the state at the start of that date, then the
    state is updated. state is the table as of the cutoff.

    The play-by-play row wins when both sources cover a game. Known limit:
    two ESPN files for the same game would be counted twice (same as the jq).
    """
    BX = {}
    for b in box_rows:
        BX[b["d"] + "|" + b["h"]] = b
    have = set(g["d"] + "|" + g["h"] for g in pen_rows if g["src"] == "nhl_pbp")
    games = []
    for g in pen_rows:
        key = g["d"] + "|" + g["h"]
        if not (g["src"] == "nhl_pbp" or (g["src"] == "espn" and key not in have)):
            continue
        if not (g["d"] < cutoff):
            continue
        bx = BX.get(key)
        if bx is None:
            continue
        B = [r for r in bx["B"] if r["toi"] > 0]
        NM = {}
        for r in bx["B"]:
            NM[r["s"] + "|" + r["nk"]] = r["id"]
        DR = {}
        TK = {}
        unres = 0
        for e in g["P"]:
            if not (e["u"] > 0 and e["c"] == 0):
                continue
            if g["src"] == "espn":
                cb = NM.get(e["sd"] + "|" + e["cbn"]) if e.get("cbn") else None
                db = NM.get(other_side(e["sd"]) + "|" + e["dbn"]) if e.get("dbn") else None
                ncb = 1 if e.get("cbn") else 0
                ndb = 1 if e.get("dbn") else 0
            else:
                cb = e.get("cb")
                db = e.get("db")
                ncb = 1 if cb else 0
                ndb = 1 if db else 0
            if db is not None:
                DR[str(db)] = DR.get(str(db), 0) + 1
            if cb is not None:
                TK[str(cb)] = TK.get(str(cb), 0) + 1
            unres += (ncb - (1 if cb is not None else 0)) + (ndb - (1 if db is not None else 0))
        games.append({
            "gid": g["gid"] if g.get("gid") is not None else bx["gid"],
            "d": g["d"], "h": g["h"], "a": g["a"], "hg": bx.get("hg"), "ag": bx.get("ag"),
            "src": g["src"], "ppo_h": g["ppo_h"], "ppo_a": g["ppo_a"],
            "pp_h": g.get("pp_h"), "pp_a": g.get("pp_a"),
            "off_h": g.get("off_h"), "off_a": g.get("off_a"),
            "B": B, "DR": DR, "TK": TK, "unres": unres,
        })
    games.sort(key=lambda x: (x["d"], x["gid"]))

    st = {"T": {}, "PL": {}, "LG": {"tg": 0, "ppo": 0, "toi": 0, "dr": 0, "tk": 0},
          "RQ": [], "last": None, "ng": 0}
    rows = []
    i = 0
    while i < len(games):
        j = i
        while j < len(games) and games[j]["d"] == games[i]["d"]:
            j += 1
        day = games[i:j]
        lo, lor, ldr, ltk = _league(st)
        # 1. emit every game of the date from the state at the start of the date
        for g in day:
            H = _team_feat(st["T"], g["h"], lo)
            A = _team_feat(st["T"], g["a"], lo)
            xoh = H["dr"] * A["tk"] / lo
            xoa = A["dr"] * H["tk"] / lo
            rows.append({
                "k": "g", "gid": g["gid"], "d": g["d"], "h": g["h"], "a": g["a"],
                "hg": g["hg"], "ag": g["ag"], "src": g["src"], "nh": H["n"], "na": A["n"],
                "lo": lo, "lo_r": lor, "ldr": ldr * 3600, "ltk": ltk * 3600,
                "H": {"dr": H["dr"], "tk": H["tk"]}, "A": {"dr": A["dr"], "tk": A["tk"]},
                "xo_h": xoh, "xo_a": xoa, "xo": xoh + xoa, "unres": g["unres"],
                "R": {"ppo_h": g["ppo_h"], "ppo_a": g["ppo_a"], "pp_h": g["pp_h"],
                      "pp_a": g["pp_a"], "off_h": g["off_h"], "off_a": g["off_a"]},
            })
            for b in g["B"]:
                k = str(b["id"])
                p = st["PL"].get(k) or {"n": 0, "toi": 0, "dr": 0, "tk": 0}
                home = b["s"] == "h"
                rows.append({
                    "k": "p", "gid": g["gid"], "d": g["d"], "id": b["id"], "nm": b["nm"],
                    "pos": b["pos"], "t": g["h"] if home else g["a"],
                    "o": g["a"] if home else g["h"], "hm": 1 if home else 0,
                    "n": p["n"], "ptoi": p["toi"], "pdr": p["dr"], "ptk": p["tk"],
                    "dr60": (p["dr"] + PLAYER_SHRINK_SEC * ldr) / (p["toi"] + PLAYER_SHRINK_SEC) * 3600,
                    "tk60": (p["tk"] + PLAYER_SHRINK_SEC * ltk) / (p["toi"] + PLAYER_SHRINK_SEC) * 3600,
                    "lo": lo, "lo_r": lor,
                    "xo": xoh if home else xoa, "xk": xoa if home else xoh,
                    "tn": H["n"] if home else A["n"], "on": A["n"] if home else H["n"],
                    "y": {"dr": g["DR"].get(k, 0), "tk": g["TK"].get(k, 0), "toi": b["toi"],
                          "g": b["g"], "a": b["a"], "sog": b["sog"], "pim": b["pim"],
                          "ppg": b["ppg"],
                          "ppo": g["ppo_h"] if home else g["ppo_a"],
                          "pko": g["ppo_a"] if home else g["ppo_h"]},
                })
        # 2. then update the state with the whole date
        for g in day:
            x = st["T"].get(g["h"]) or {"n": 0, "dr": 0, "tk": 0}
            st["T"][g["h"]] = {"n": x["n"] + 1, "dr": x["dr"] + g["ppo_h"], "tk": x["tk"] + g["ppo_a"]}
            x = st["T"].get(g["a"]) or {"n": 0, "dr": 0, "tk": 0}
            st["T"][g["a"]] = {"n": x["n"] + 1, "dr": x["dr"] + g["ppo_a"], "tk": x["tk"] + g["ppo_h"]}
            L = st["LG"]
            L["tg"] += 2
            L["ppo"] += g["ppo_h"] + g["ppo_a"]
            L["toi"] += sum(b["toi"] for b in g["B"])
            L["dr"] += sum(g["DR"].get(str(b["id"]), 0) for b in g["B"])
            L["tk"] += sum(g["TK"].get(str(b["id"]), 0) for b in g["B"])
            st["RQ"] = (st["RQ"] + [g["ppo_h"] + g["ppo_a"]])[-ROLL_GAMES:]
            st["ng"] += 1
            st["last"] = g["d"]
            for b in g["B"]:
                k = str(b["id"])
                p = st["PL"].get(k) or {"n": 0, "toi": 0, "dr": 0, "tk": 0}
                st["PL"][k] = {
                    "n": p["n"] + 1, "toi": p["toi"] + b["toi"],
                    "dr": p["dr"] + g["DR"].get(k, 0), "tk": p["tk"] + g["TK"].get(k, 0),
                    "nm": b["nm"], "t": g["h"] if b["s"] == "h" else g["a"],
                }
        i = j
    lo, lor, ldr, ltk = _league(st)
    state = {"k": "state", "cutoff": cutoff, "asof": st["last"], "games": st["ng"],
             "lo": lo, "lo_r": lor, "ldr60": ldr * 3600, "ltk60": ltk * 3600,
             "T": st["T"], "PL": st["PL"]}
    return rows, state


# ---------------------------------------------------------------- stage C

def flags_for(xi, ki, tn, on):
    """Labels only. xi = own expected chances / league; ki = same for the opponent."""
    ok = tn >= MIN_TEAM_GAMES and on >= MIN_TEAM_GAMES
    out = []
    if not ok:
        out.append("THIN_TEAM_HISTORY")
    if ok and xi >= IDX_HIGH:
        out.append("PP_CHANCES_HIGH")
    if ok and xi <= IDX_LOW:
        out.append("PP_CHANCES_LOW")
    if ok and ki >= IDX_HIGH:
        out.append("SHORTHANDED_HIGH")
    return out


def shadow_rows(state, schedule, targets, legs, slate):
    """state + slate schedule + skater targets + candidate legs -> shadow rows.

    targets: [{g: NHL game id (str), id: NHL player id (str), nm, t, opp, ha, start}]
    legs:    forward-tracker style rows {ticker, market, side, threshold, player,
             team, tip, logged_at, ask, bid, cal_p, model_p}
    """
    S = state
    lo = S["lo"]
    game_rows = []
    for wk in schedule.get("gameWeek", []):
        if wk.get("date") != slate:
            continue
        for g in wk.get("games", []):
            H = _team_feat(S["T"], g["homeTeam"]["abbrev"], lo)
            A = _team_feat(S["T"], g["awayTeam"]["abbrev"], lo)
            xoh = H["dr"] * A["tk"] / lo
            xoa = A["dr"] * H["tk"] / lo
            game_rows.append({
                "schema_version": SCHEMA, "row_type": "game", "feed": FEED, "sport": "nhl",
                "shadow_only": True, "slate_date": slate, "event_id": str(g["id"]),
                "start_utc": g.get("startTimeUTC"),
                "home": g["homeTeam"]["abbrev"], "away": g["awayTeam"]["abbrev"],
                "state_cutoff": S["cutoff"], "state_last_game_d": S["asof"],
                "state_games": S["games"],
                "leak_ok": bool(S["asof"] < slate and S["cutoff"] <= slate),
                "league_ppo": r4(lo), "league_ppo_recent": r4(S["lo_r"]),
                "home_games": H["n"], "away_games": A["n"],
                "home_draw_pg": r4(H["dr"]), "home_take_pg": r4(H["tk"]),
                "away_draw_pg": r4(A["dr"]), "away_take_pg": r4(A["tk"]),
                "xo_home": r4(xoh), "xo_away": r4(xoa),
                "xo_home_cal": r4(xoh * S["lo_r"] / lo), "xo_away_cal": r4(xoa * S["lo_r"] / lo),
                "xo_idx_home": r4(xoh / lo), "xo_idx_away": r4(xoa / lo),
                "game_idx": r4((xoh + xoa) / (2 * lo)),
                "flags_home": flags_for(xoh / lo, xoa / lo, H["n"], A["n"]),
                "flags_away": flags_for(xoa / lo, xoh / lo, A["n"], H["n"]),
                "prob_adjustment": 0, "action": "LOG_ONLY", "stake_change_usd": 0.0,
            })
    GM = {g["event_id"]: g for g in game_rows}

    player_rows = []
    for t in targets:
        g = GM.get(t["g"])
        if g is None:
            continue
        p = S["PL"].get(t["id"]) or {"n": 0, "toi": 0, "dr": 0, "tk": 0}
        home = t["t"] == g["home"]
        xo = g["xo_home"] if home else g["xo_away"]
        xk = g["xo_away"] if home else g["xo_home"]
        tn = g["home_games"] if home else g["away_games"]
        on = g["away_games"] if home else g["home_games"]
        dr60 =(p["dr"] + PLAYER_SHRINK_SEC * S["ldr60"] / 3600) / (p["toi"] + PLAYER_SHRINK_SEC) * 3600
        tk60 = (p["tk"] + PLAYER_SHRINK_SEC * S["ltk60"] / 3600) / (p["toi"] + PLAYER_SHRINK_SEC) * 3600
        dr48 = (p["dr"] + PLAYER_SHRINK_SEC_CAL * S["ldr60"] / 3600) / (p["toi"] + PLAYER_SHRINK_SEC_CAL) * 3600
        tk48 = (p["tk"] + PLAYER_SHRINK_SEC_CAL * S["ltk60"] / 3600) / (p["toi"] + PLAYER_SHRINK_SEC_CAL) * 3600
        at = (p["toi"] / p["n"]) if p["n"] > 0 else 0
        player_rows.append({
            "schema_version": SCHEMA, "row_type": "player", "feed": FEED, "sport": "nhl",
            "shadow_only": True, "slate_date": slate, "event_id": t["g"],
            "start_utc": t.get("start"), "team": t["t"], "opponent": t.get("opp"),
            "home_away": t.get("ha"), "player_id": t["id"], "player_name": t["nm"],
            "player_key": letters(t["nm"]),
            "state_cutoff": S["cutoff"], "state_last_game_d": S["asof"],
            "team_games": tn, "opp_games": on, "player_games": p["n"],
            "player_toi_sec": p["toi"], "pen_drawn": p["dr"], "pen_taken": p["tk"],
            "dr60": r4(dr60), "tk60": r4(tk60), "dr60_k48": r4(dr48), "tk60_k48": r4(tk48),
            "p_draw_1plus": r4(1 - math.exp(0 - dr48 * at / 3600 * S["lo_r"] / S["lo"])),
            "p_take_1plus": r4(1 - math.exp(0 - tk48 * at / 3600 * S["lo_r"] / S["lo"])),
            "league_ppo": g["league_ppo"], "xo": xo, "xk": xk,
            "xo_cal": r4(xo * S["lo_r"] / S["lo"]), "xk_cal": r4(xk * S["lo_r"] / S["lo"]),
            "xo_idx": r4(xo / lo), "xk_idx": r4(xk / lo),
            "flags": flags_for(xo / lo, xk / lo, tn, on)
                     + (["THIN_PLAYER_HISTORY"] if p["n"] < MIN_PLAYER_GAMES else []),
            "pp_cluster": t["g"] + "|" + t["t"],
            "prob_adjustment": 0, "action": "LOG_ONLY", "stake_change_usd": 0.0,
        })
    PM = {p["team"] + "|" + p["player_key"]: p for p in player_rows}

    leg_rows = []
    for l in legs:
        p = PM.get(l["team"] + "|" + letters(l["player"]))
        row = {
            "schema_version": LEG_SCHEMA, "row_type": "leg", "feed": FEED, "sport": "nhl",
            "shadow_only": True, "slate_date": slate, "ticker": l["ticker"],
            "series": l["ticker"].split("-")[0], "market": l.get("market"),
            "side": l["side"], "rung": l.get("threshold"), "player_name": l["player"],
            "team": l["team"], "tip_local": l.get("tip"),
            "quote_logged_at": l.get("logged_at"),
            "quote_before_tip": bool(l["logged_at"] < l["tip"]),
            "ask": l.get("ask"), "bid": l.get("bid"),
            "width": jround((l["ask"] - l["bid"]) * 100) / 100,
            "cal_p": l.get("cal_p"), "model_p": l.get("model_p"),
            "is_prot": "PROT" in l["ticker"], "joined": p is not None,
        }
        if p is None:
            row["flags"] = ["NO_FEATURE_ROW"]
        else:
            for f in ("event_id", "player_id", "team_games", "opp_games", "player_games",
                      "xo", "xk", "xo_cal", "xo_idx", "xk_idx", "dr60", "tk60",
                      "p_draw_1plus", "p_take_1plus", "flags", "pp_cluster"):
                row[f] = p[f]
        row.update({
            # The one pre-registered flag: NO points ceilings only. Never a YES leg.
            "flag_applies": bool(p is not None and l["side"] == "no"
                                 and l.get("market") == "player_points"
                                 and "PP_CHANCES_HIGH" in p["flags"]),
            "promoted": False, "action": "LOG_ONLY", "gate_decision_changed": False,
            "leg_adjust_pp": 0.0, "stake_change_usd": 0.0,
            "result": None, "own_ppo": None, "own_pko": None,
            "player_drawn": None, "player_taken": None,
        })
        leg_rows.append(row)
    return game_rows + player_rows + leg_rows


def ticket_pp_exposure(leg_rows, max_no_per_cluster=2):
    """Informational helper for the parlay builder and the Dabble 16-leg builder.

    Counts NO points legs that share one team's power play (same game, same
    team). Same-team NO 2+ legs had a residual correlation of 0.155 (CLA-154,
    13 dates) and 0.090 (Dec 26 forward day); opposing-team pairs about zero.
    Returns a hint only. It never removes a leg and never changes a stake.
    """
    counts = {}
    flagged = 0
    for r in leg_rows:
        if r.get("row_type") != "leg" or not r.get("joined"):
            continue
        if r.get("side") == "no" and r.get("market") == "player_points":
            counts[r["pp_cluster"]] = counts.get(r["pp_cluster"], 0) + 1
            if r.get("flag_applies"):
                flagged += 1
    worst = max(counts.values()) if counts else 0
    return {
        "clusters": counts, "max_cluster_legs": worst, "flagged_no_legs": flagged,
        "hint": "DIVERSIFY_PP_CLUSTER" if worst > max_no_per_cluster else "NONE",
        "action": "LOG_ONLY", "stake_change_usd": 0.0,
    }


# ---------------------------------------------------------------- stage D

def postmortem_rows(graded_legs):
    """Graded legs (joined to the as-of features and the realised box) -> tags.

    Realised fields are descriptions of what happened. They are never features.
    """
    out = []
    for l in graded_legs:
        if not l.get("j"):
            continue
        ok = l["tn"] >= MIN_TEAM_GAMES and l["on"] >= MIN_TEAM_GAMES
        xi = l["xo"] / l["lo"]
        ki = l["xk"] / l["lo"]
        pre = []
        if ok and xi >= IDX_HIGH:
            pre.append("PP_CHANCES_HIGH")
        if ok and xi <= IDX_LOW:
            pre.append("PP_CHANCES_LOW")
        if ok and ki >= IDX_HIGH:
            pre.append("SHORTHANDED_HIGH")
        tags = []
        if l["w"] == 0 and l["side"] == "no" and l["rppo"] >= 4:
            tags.append("PP_CHANCE_GAME")
        if l["w"] == 0 and l["side"] == "yes" and l["pim"] >= 10:
            tags.append("MISCONDUCT_EXIT")
        if l["w"] == 0 and l["side"] == "yes" and l["rpko"] >= 5:
            tags.append("SHORTHANDED_GAME")
        out.append({
            "schema_version": PM_SCHEMA, "row_type": "postmortem", "slate_date": l["d"],
            "leg": l["l"], "side": l["side"], "rung": l["th"], "player_name": l["pl"],
            "team": l["tm"], "event_id": str(l["g"]), "player_id": str(l["id"]),
            "ask": l.get("ask"), "bid": l.get("bid"), "cal_p": l.get("cp"),
            "xo_idx": jround(xi * 10000) / 10000, "xk_idx": jround(ki * 10000) / 10000,
            "pre_flags": pre, "result": "win" if l["w"] == 1 else "loss",
            "points": l.get("pts"), "own_ppo": l["rppo"], "own_pko": l["rpko"],
            "player_drawn": l.get("rdr"), "player_taken": l.get("rtk"), "pim": l["pim"],
            "tags": tags, "pp_cluster": str(l["g"]) + "|" + l["tm"],
        })
    return out


# ---------------------------------------------------------------- io + cli

def read_json_stream(path):
    """Read a file holding one or more JSON values (JSONL or concatenated)."""
    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read()
    dec = json.JSONDecoder()
    out = []
    i = 0
    n = len(text)
    while i < n:
        while i < n and text[i].isspace():
            i += 1
        if i >= n:
            break
        obj, i = dec.raw_decode(text, i)
        out.append(obj)
    return out


def approx_equal(a, b, tol=1e-9):
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(approx_equal(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(approx_equal(x, y, tol) for x, y in zip(a, b))
    return a == b


def run_fixture_pipeline(tests_dir):
    """Run every stage on the fixtures; return {stage: (got, expected)}."""
    j = lambda name: os.path.join(tests_dir, name)
    a1 = [stage_a1(g) for g in read_json_stream(j("fixture_pbp_game.json"))]
    a2 = [r for r in (stage_a2(s) for s in read_json_stream(j("fixture_espn.json"))) if r]
    bx = [stage_box(b) for b in read_json_stream(j("fixture_box.json"))]
    rows, state = build_state(a1 + a2, bx, "2026-12-27")
    c = shadow_rows(read_json_stream(j("fixture_state.json"))[0],
                    read_json_stream(j("fixture_schedule.json"))[0],
                    read_json_stream(j("fixture_targets.jsonl")),
                    read_json_stream(j("fixture_legs.jsonl")), "2026-12-27")
    d = postmortem_rows(read_json_stream(j("fixture_pm_legs.jsonl")))
    return {
        "a1": (a1, read_json_stream(j("out_stage_a1.jsonl"))),
        "a2": (a2, read_json_stream(j("out_stage_a2.jsonl"))),
        "box": (bx, read_json_stream(j("out_stage_box.jsonl"))),
        "b": (rows + [state], read_json_stream(j("out_stage_b.jsonl"))),
        "c": (c, read_json_stream(j("out_stage_c.jsonl"))),
        "d": (d, read_json_stream(j("out_stage_d.jsonl"))),
    }


def selftest():
    here = os.path.dirname(os.path.abspath(__file__))
    res = run_fixture_pipeline(os.path.join(here, "tests"))
    bad = 0
    for stage, (got, exp) in res.items():
        ok = approx_equal(got, exp)
        print("stage %-3s rows %3d  %s" % (stage, len(got), "OK" if ok else "MISMATCH"))
        if not ok:
            bad += 1
    print("selftest:", "PASS" if bad == 0 else "FAIL (%d stages)" % bad)
    return 0 if bad == 0 else 1


def _dump(rows):
    for r in rows:
        sys.stdout.write(json.dumps(r, separators=(",", ":")) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-244 NHL penalty-drawing shadow feed (log only)")
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    for name in ("a1", "a2", "box"):
        sp = sub.add_parser(name)
        sp.add_argument("files", nargs="+")
    sp = sub.add_parser("b")
    sp.add_argument("--cutoff", required=True, help="slate date; games on or after it are ignored")
    sp.add_argument("--pen", nargs="+", required=True, help="stage a1 / a2 JSONL files")
    sp.add_argument("--box", nargs="+", required=True, help="stage box JSONL files")
    sp.add_argument("--state-only", action="store_true")
    sp = sub.add_parser("c")
    sp.add_argument("--slate", required=True)
    sp.add_argument("--state", required=True)
    sp.add_argument("--schedule", required=True)
    sp.add_argument("--targets", required=True)
    sp.add_argument("--legs", required=True)
    sp = sub.add_parser("d")
    sp.add_argument("legs")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if args.cmd == "a1":
        _dump([stage_a1(g) for f in args.files for g in read_json_stream(f)])
    elif args.cmd == "a2":
        _dump([r for f in args.files for r in (stage_a2(s) for s in read_json_stream(f)) if r])
    elif args.cmd == "box":
        _dump([stage_box(b) for f in args.files for b in read_json_stream(f)])
    elif args.cmd == "b":
        pen = [r for f in args.pen for r in read_json_stream(f)]
        box = [r for f in args.box for r in read_json_stream(f)]
        rows, state = build_state(pen, box, args.cutoff)
        _dump([state] if args.state_only else rows + [state])
    elif args.cmd == "c":
        _dump(shadow_rows(read_json_stream(args.state)[0], read_json_stream(args.schedule)[0],
                          read_json_stream(args.targets), read_json_stream(args.legs), args.slate))
    elif args.cmd == "d":
        _dump(postmortem_rows(read_json_stream(args.legs)))
    else:
        ap.print_help()
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
