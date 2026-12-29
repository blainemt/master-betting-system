#!/usr/bin/env python3
"""zone3_allowance.py -- CLA-232 shadow prototype, catalog item NBA-05
(opponent corner and above-the-break three-point allowance).

STATUS: NOT EXECUTED. Python was refused in the worker session that wrote this
file. Every number in the report came from the jq stage programs saved beside
this file (stage_a_zone_counts.jq, stage_b_asof_state.jq, stage_c_shadow.jq,
stage_d_leg_flags.jq). This module is a line-for-line port of those programs.
Before trusting it, run:

    python3 zone3_allowance.py --selftest
    python3 -m unittest test_zone3_allowance -v

Both compare this port against the jq outputs stored in tests/expected_*.jsonl.

Shadow only: every row carries promoted=false, action="NONE" and a $0.00 stake
change. Nothing here reads a SQLite database, places an order or sends an RFQ.

Inputs (all plain JSON on disk):
  data/raw/nba_v2/summary/*.json          ESPN summaries (box score + plays)
  data/raw/nba_v2/scoreboard/*.json       schedule, to count games not on disk
  data/predictions/nba_<date>.json        slate players, injury status, minutes
  data/_guardian_paid_feeds/cleaning_the_glass/<date>/league_defense_shooting_frequency_*.csv
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import sys
from datetime import date, datetime, timedelta

SCHEMA = "cla232.nba05.v1"
LEG_SCHEMA = "cla232.nba05.leg.v1"

CORNER_Y_MAX = 9        # ESPN feet from the baseline; basket at (25, 0)
HEAVE_Y_MIN = 33        # beyond this the attempt is an end-of-period heave
BAD_Y_MIN = -8          # below this the coordinate is unusable
WINDOW = 20             # player games in the corner-share window
MIN_GAMES = 8           # prior games needed for player and for opponent
PRIOR_CORNER = 2.76     # 10 pseudo attempts at the 27.6% league corner share
PRIOR_N = 10
ZONE_CUT = 0.03         # |log zone index| cut for ZONE_HI / ZONE_LO (CLA-142 H1)
H2_CUT = 0.015          # summed defence deviation cut (CLA-142 H2)
PERSIST = 0.61          # team-level carry-over of 3PA frequency allowed (CLA-142 s5)
STALE_DAYS = 3
INCOMPLETE_SHARE = 0.25
KALSHI_TEAM = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "NO": "NOP", "WSH": "WAS"}
SUFFIXES = {"jr", "sr", "ii", "iii", "iv"}
SUM_KEYS = ("fga", "c3a", "c3m", "ab3a", "ab3m", "tpa", "tpm", "pts")
PLAYER_APPLIES = ["KXNBA3PTPROT", "KXNBA3PT", "KXNBAPTSPROT", "KXNBAPTS", "dabble:player_threes",
                  "dabble:player_threes_alternate", "dabble:player_points"]
GAME_APPLIES = ["KXNBATOTAL", "KXNBATEAMTOTAL"]
PLAYER_NOTE = ("shadow only; play-by-play twin of opponent corner and above-the-break three-point attempt "
               "frequency allowed; accuracy allowed is deliberately absent; no leg, rung, price or stake may "
               "change on this row")
GAME_NOTE = ("shadow only; summed three-point attempt frequency allowed by both defences against league; "
             "hypothesis H2 log, no total or spread leg may change on this row")


# ----------------------------------------------------------------- helpers
def jround(x):
    """jq rounds half away from zero; Python's round() is banker's rounding."""
    return math.floor(x + 0.5) if x >= 0 else -math.floor(-x + 0.5)


def r4(x):
    return None if x is None else jround(x * 10000) / 10000


def slate_date(tip_utc):
    """Slate date = tip time (UTC) minus 10 hours, as a date string."""
    t = datetime.strptime(tip_utc, "%Y-%m-%dT%H:%MZ") - timedelta(hours=10)
    return t.strftime("%Y-%m-%d")


def day_diff(a, b):
    if a is None or b is None:
        return None
    return (date.fromisoformat(a) - date.fromisoformat(b)).days


def _ascii_lower(s):
    return "".join(c.lower() if "A" <= c <= "Z" else c for c in s)


def _ascii_upper(s):
    return "".join(c.upper() if "a" <= c <= "z" else c for c in s)


def nrm(name):
    return "".join(c for c in _ascii_lower(name) if "a" <= c <= "z")


def _clean(name):
    return _ascii_lower("".join(c for c in name if ord(c) not in (39, 8217, 46)))


def _tokens(text):
    return [t for t in text.split(" ") if t and t not in SUFFIXES]


def player_key(name):
    return " ".join(_tokens(_clean(name).replace("-", " ")))


def kalshi_team(espn_abbr):
    return KALSHI_TEAM.get(espn_abbr, espn_abbr)


def kalshi_prefix(name, espn_team):
    k = _tokens(_clean(name))
    body = _ascii_upper((k[0][0:1] if k else "") + "".join(k[1:]))
    return kalshi_team(espn_team) + "".join(c for c in body if "A" <= c <= "Z")


def poisson_ge(mu, k):
    """P(X >= k) for X ~ Poisson(mu)."""
    term, total = math.exp(-mu), 0.0
    for i in range(k):
        total += term
        term = term * mu / (i + 1)
    return 1 - total


def _tonum(text):
    try:
        return int(text)
    except (TypeError, ValueError):
        try:
            return float(text)
        except (TypeError, ValueError):
            return 0


# ----------------------------------------------------------------- stage A
def zone_of(y):
    """'c' corner, 'a' above the break, 'h' heave or unusable coordinate."""
    cy = 99 if y is None else y
    if cy > HEAVE_Y_MIN or cy < BAD_Y_MIN:
        return "h"
    return "c" if cy <= CORNER_Y_MAX else "a"


def _count(shots):
    return {"c3a": sum(1 for s in shots if s["z"] == "c"),
            "c3m": sum(1 for s in shots if s["z"] == "c" and s["m"]),
            "ab3a": sum(1 for s in shots if s["z"] == "a"),
            "ab3m": sum(1 for s in shots if s["z"] == "a" and s["m"]),
            "hv": sum(1 for s in shots if s["z"] == "h"),
            "hvm": sum(1 for s in shots if s["z"] == "h" and s["m"])}


def stage_a(summary):
    """One ESPN summary dict -> one game row (same keys as stage_a_zone_counts.jq)."""
    shots = []
    for p in summary.get("plays") or []:
        if p.get("shootingPlay") is not True:
            continue
        if "Free Throw" in ((p.get("type") or {}).get("text") or ""):
            continue
        parts = p.get("participants") or []
        pid = (parts[0].get("athlete") or {}).get("id") if parts else None
        shots.append({"id": pid, "tm": (p.get("team") or {}).get("id"),
                      "m": p.get("scoringPlay") is True, "p3": p.get("pointsAttempted") == 3,
                      "z": zone_of((p.get("coordinate") or {}).get("y"))})
    by_player, by_team = {}, {}
    for s in shots:
        if s["p3"] and s["id"] is not None:
            by_player.setdefault(s["id"], []).append(s)
        by_team.setdefault(s["tm"] if s["tm"] is not None else "x", []).append(s)
    S = {k: _count(v) for k, v in by_player.items()}
    T = {}
    for k, v in by_team.items():
        row = _count([s for s in v if s["p3"]])
        row["pfga"] = len(v)
        row["pfgm"] = sum(1 for s in v if s["m"])
        T[k] = row
    comp = summary["header"]["competitions"][0]
    teams = []
    for c in comp["competitors"]:
        row = {"a": c["team"]["abbreviation"], "tid": c["team"]["id"], "ha": c["homeAway"],
               "s": _tonum(c.get("score") or "0")}
        row.update(T.get(c["team"]["id"], {}))
        teams.append(row)
    players = []
    for grp in (summary.get("boxscore") or {}).get("players") or []:
        t = grp["team"]["abbreviation"]
        st = grp["statistics"][0]
        names = st["names"]
        for a in st.get("athletes") or []:
            stats = a.get("stats") or []
            if not stats:
                continue

            def g(key, stats=stats, names=names):
                return stats[names.index(key)] if key in names else "0"

            def part(key, i):
                bits = g(key).split("-")
                return _tonum(bits[i]) if len(bits) > i else 0

            row = {"t": t, "id": a["athlete"]["id"], "n": a["athlete"]["displayName"],
                   "pos": (a["athlete"].get("position") or {}).get("abbreviation"), "s": a.get("starter"),
                   "min": _tonum(g("MIN")), "pts": _tonum(g("PTS")), "oreb": _tonum(g("OREB")),
                   "tpm": part("3PT", 0), "tpa": part("3PT", 1), "fgm": part("FG", 0), "fga": part("FG", 1),
                   "fta": part("FT", 1)}
            row.update(S.get(a["athlete"]["id"], {"c3a": 0, "c3m": 0, "ab3a": 0, "ab3m": 0, "hv": 0}))
            players.append(row)
    return {"id": summary["header"]["id"], "dt": comp["date"], "teams": teams, "players": players}


# ----------------------------------------------------------------- stage B
def _zero():
    d = {"n": 0}
    d.update({k: 0 for k in SUM_KEYS})
    return d


def _sum_rows(rows):
    out = _zero()
    for r in rows:
        out["n"] += 1
        for k in SUM_KEYS:
            out[k] += r["o"][k]
    return out


def indices(D, L):
    """Opponent block D against league block L -> frequency indices, or None."""
    if D is None or D["fga"] == 0 or L["fga"] == 0 or L["c3a"] == 0 or L["ab3a"] == 0:
        return None
    lc, la = L["c3a"] / L["fga"], L["ab3a"] / L["fga"]
    c3f, ab3f = D["c3a"] / D["fga"], D["ab3a"] / D["fga"]
    return {"c3f": c3f, "ab3f": ab3f, "idx_corner": c3f / lc, "idx_atb": ab3f / la,
            "idx_flat": ((D["c3a"] + D["ab3a"]) / D["fga"]) / (lc + la),
            "dev3": ((D["c3a"] + D["ab3a"]) / D["fga"]) - (lc + la)}


def corner_share(c3a, ab3a):
    return (c3a + PRIOR_CORNER) / (c3a + ab3a + PRIOR_N)


def log_zone(cs, ix):
    return None if ix is None else math.log(cs * ix["idx_corner"] + (1 - cs) * ix["idx_atb"])


def stage_b(games, sched, targets):
    """As-of state rows. Every sum uses games whose slate date is strictly
    before the target slate (stage_b_asof_state.jq)."""
    tg_rows = []
    for g in games:
        sd = slate_date(g["dt"])
        for me in g["teams"]:
            for op in g["teams"]:
                if op["a"] == me["a"]:
                    continue
                pl = [p for p in g["players"] if p["t"] == me["a"]]
                tg_rows.append({"g": g["id"], "sd": sd, "t": me["a"], "opp": op["a"],
                                "o": {"fga": sum(p["fga"] for p in pl), "c3a": me["c3a"], "c3m": me["c3m"],
                                      "ab3a": me["ab3a"], "ab3m": me["ab3m"],
                                      "tpa": sum(p["tpa"] for p in pl), "tpm": sum(p["tpm"] for p in pl),
                                      "pts": me["s"]}})
    pg = []
    for g in games:
        sd = slate_date(g["dt"])
        for p in g["players"]:
            if p["min"] > 0:
                row = {k: p[k] for k in ("id", "n", "t", "pos", "min", "pts", "tpm", "tpa", "fga",
                                         "c3a", "c3m", "ab3a", "ab3m")}
                row["sd"] = sd
                pg.append(row)
    pg.sort(key=lambda r: r["sd"])                      # stable, like jq sort_by
    by_id, name_id, kp_id = {}, {}, {}
    for r in pg:
        by_id.setdefault(r["id"], []).append(r)
        name_id[nrm(r["n"])] = r["id"]
        kp_id[kalshi_prefix(r["n"], r["t"])] = r["id"]
    sc = [dict(e, sd=slate_date(e["dt"])) for e in sched]
    out = []
    for d in sorted({t["slate"] for t in targets}):
        prior = [r for r in tg_rows if r["sd"] < d]
        L = _sum_rows(prior)
        by_opp = {}
        for r in prior:
            by_opp.setdefault(r["opp"], []).append(r)
        DEF = {}
        for opp, rows in by_opp.items():
            rows = sorted(rows, key=lambda r: r["sd"])
            DEF[opp] = {"D": _sum_rows(rows), "D10": _sum_rows(rows[-10:]), "last": rows[-1]["sd"]}
        SN = {}
        for e in sc:
            if e["sd"] < d:
                for x in e["tm"]:
                    SN[x] = SN.get(x, 0) + 1
        for t in targets:
            if t["slate"] != d:
                continue
            pid = t.get("id")
            if pid is None:
                pid = kp_id.get(t["kp"]) if t.get("kp") is not None else name_id.get(nrm(t.get("nm") or ""))
            h = [r for r in by_id.get(pid, []) if r["sd"] < d]
            w = h[-WINDOW:]
            team = t.get("t") or (h[-1]["t"] if h else None)
            od, td = DEF.get(t.get("opp")), DEF.get(team)
            ix = indices(od["D"], L) if od else None
            ix10 = indices(od["D10"], L) if od else None
            ixt = indices(td["D"], L) if td else None
            P = {"nw": len(w), "gp": len(h), "last": w[-1]["sd"] if w else None,
                 "last_t": w[-1]["t"] if w else None, "pos": w[-1]["pos"] if w else None}
            for k in ("min", "pts", "tpm", "tpa", "fga", "c3a", "c3m", "ab3a", "ab3m"):
                P[k] = sum(r[k] for r in w)
            cs = corner_share(P["c3a"], P["ab3a"])
            nw = P["nw"]
            out.append({
                "tg": t["tg"], "slate": d, "g": t.get("g"), "id": pid, "kp": t.get("kp"),
                "nm": t.get("nm") or (h[-1]["n"] if h else None), "t": team, "opp": t.get("opp"),
                "ha": t.get("ha"), "dt": t.get("dt"), "inj": t.get("inj"), "pm": t.get("pm"), "fg": t.get("fg"),
                "P": P,
                "OD": dict(od["D"], last=od["last"]) if od else None,
                "OD10": od["D10"] if od else None,
                "TD": dict(td["D"], last=td["last"]) if td else None,
                "L": L,
                "f": {"cs": cs, "ix": ix, "ix10": ix10, "lz": log_zone(cs, ix), "lz10": log_zone(cs, ix10),
                      "own_dev3": ixt["dev3"] if ixt else None,
                      "game_xtf": (ix["dev3"] + ixt["dev3"]) if (ix and ixt) else None,
                      "mu3": P["tpm"] / nw if nw > 0 else None,
                      "a3": P["tpa"] / nw if nw > 0 else None,
                      "pmin": P["min"] / nw if nw > 0 else None,
                      "dep": 3 * P["tpm"] / max(P["pts"], 1),
                      "d_opp": day_diff(d, od["last"]) if od else None,
                      "d_pl": day_diff(d, P["last"]),
                      "miss_opp": SN.get(t.get("opp"), 0) - (od["D"]["n"] if od else 0),
                      "miss_team": SN.get(team, 0) - (td["D"]["n"] if td else 0),
                      "sched_opp": SN.get(t.get("opp"), 0)}})
    return out


# ----------------------------------------------------------------- stage C
def _status(r):
    f = r["f"]
    if r["P"]["nw"] == 0:
        return "NO_HISTORY"
    if r["P"]["nw"] < MIN_GAMES or ((r["OD"] or {}).get("n") or 0) < MIN_GAMES:
        return "THIN_SAMPLE"
    d_opp = f["d_opp"] if f["d_opp"] is not None else 99
    d_pl = f["d_pl"] if f["d_pl"] is not None else 99
    return "OK_STALE" if (d_opp > STALE_DAYS or d_pl > STALE_DAYS) else "OK"


def _ceiling_rung(mu3):
    if not mu3 or mu3 <= 0:
        return None
    for k in range(2, 15):
        if poisson_ge(mu3, k) <= 0.10:
            return k
    return None


def _vendor(vendor, team, slate):
    """Vendor indices, only for slates strictly after the snapshot date."""
    v = vendor.get(team)
    if v is None or not slate > v["snap"]:
        return None, None
    return v, {"ic": v["c3f"] / v["lg_c3f"], "ia": v["nc3f"] / v["lg_nc3f"], "fl": v["a3f"] / v["lg_a3f"]}


def player_row(r, vendor, now_utc):
    f, P, ix = r["f"], r["P"], r["f"]["ix"]
    OD, TD = r["OD"] or {}, r["TD"] or {}
    status = _status(r)
    elig = status in ("OK", "OK_STALE")
    z3 = P["c3a"] + P["ab3a"]
    ub = None if ix is None else 1 + PERSIST * (ix["idx_flat"] - 1)
    mu3 = f["mu3"] or 0
    ck = _ceiling_rung(mu3)
    v, vx = _vendor(vendor, r["opp"], r["slate"])
    vlz = None if vx is None else math.log(f["cs"] * vx["ic"] + (1 - f["cs"]) * vx["ia"])
    lz = f["lz"]
    d_opp = f["d_opp"] if f["d_opp"] is not None else 99
    d_pl = f["d_pl"] if f["d_pl"] is not None else 99
    flags = []
    if elig and lz is not None and lz >= ZONE_CUT:
        flags.append("ZONE_HI")
    if elig and lz is not None and lz <= -ZONE_CUT:
        flags.append("ZONE_LO")
    if elig and lz is not None and lz >= ZONE_CUT and f["a3"] >= 1 and f["pmin"] >= 15:
        flags.append("H1_PLAYER")
    if elig and f["game_xtf"] is not None and f["game_xtf"] >= H2_CUT:
        flags.append("H2_GAME")
    if z3 >= 20 and P["c3a"] / z3 >= 0.45:
        flags.append("CORNER_SPECIALIST")
    if elig and lz is not None and vlz is not None and ((lz >= ZONE_CUT and vlz < 0) or (lz <= -ZONE_CUT and vlz > 0)):
        flags.append("TWIN_VENDOR_SPLIT")
    if d_opp > STALE_DAYS:
        flags.append("STALE_OPP_WINDOW")
    if P["nw"] > 0 and d_pl > STALE_DAYS:
        flags.append("STALE_PLAYER_WINDOW")
    if f["sched_opp"] > 0 and f["miss_opp"] / f["sched_opp"] > INCOMPLETE_SHARE:
        flags.append("INCOMPLETE_OPP_WINDOW")
    if P["last_t"] is not None and P["last_t"] != r["t"]:
        flags.append("TEAM_CHANGED")
    if r["inj"] == "Out":
        flags.append("LISTED_OUT")
    L = r["L"]
    kteams = (kalshi_team(r["opp"]) + kalshi_team(r["t"])) if r["ha"] == "home" else (kalshi_team(r["t"]) + kalshi_team(r["opp"]))
    dates = [x for x in (P["last"], OD.get("last"), TD.get("last")) if x is not None]
    return {
        "schema_version": SCHEMA, "row_type": "player", "generated_at_utc": now_utc, "sport": "NBA",
        "slate_date": r["slate"], "espn_event_id": r["g"], "tip_utc": r["dt"], "team": r["t"],
        "opponent": r["opp"], "home_away": r["ha"], "kalshi_teams": kteams,
        "player_id": r["id"], "player_name": r["nm"], "player_key": player_key(r["nm"]),
        "kalshi_player_prefix": kalshi_prefix(r["nm"], r["t"]), "position": P["pos"],
        "tier": "pbp_twin" if P["nw"] > 0 else "none", "status": status,
        "asof_last_player_slate": P["last"], "asof_last_opp_slate": OD.get("last"),
        "feature_max_game_date": max(dates) if dates else None,
        "days_since_player_game": f["d_pl"], "days_since_opp_game": f["d_opp"],
        "features": {
            "opp_games_prior": OD.get("n") or 0, "opp_games_scheduled": f["sched_opp"],
            "opp_games_missing": f["miss_opp"], "opp_fga_allowed": OD.get("fga"),
            "opp_c3a_allowed": OD.get("c3a"), "opp_ab3a_allowed": OD.get("ab3a"),
            "opp_c3_freq_allowed": r4(ix["c3f"]) if ix else None,
            "opp_ab3_freq_allowed": r4(ix["ab3f"]) if ix else None,
            "lg_c3_freq": r4(L["c3a"] / L["fga"]) if L["fga"] > 0 else None,
            "lg_ab3_freq": r4(L["ab3a"] / L["fga"]) if L["fga"] > 0 else None,
            "lg_team_games": L["n"],
            "idx_corner": r4(ix["idx_corner"]) if ix else None, "idx_atb": r4(ix["idx_atb"]) if ix else None,
            "idx_flat": r4(ix["idx_flat"]) if ix else None,
            "idx_flat_l10": r4(f["ix10"]["idx_flat"]) if f["ix10"] else None,
            "player_games_window": P["nw"], "player_3pa_window": z3, "player_corner_3pa_window": P["c3a"],
            "player_corner_share": r4(f["cs"]),
            "idx_zone": None if lz is None else r4(math.exp(lz)), "log_idx_zone": r4(lz),
            "log_idx_zone_l10": r4(f["lz10"]),
            "threes_made_mean_l20": r4(f["mu3"]), "threes_att_mean_l20": r4(f["a3"]),
            "minutes_mean_l20": r4(f["pmin"]), "pts_from_threes_share": r4(f["dep"]),
            "own_def_3freq_dev": r4(f["own_dev3"]), "game_xtf": r4(f["game_xtf"]),
            "ub_attempt_mult": r4(ub),
            "ub_dp_yes_1plus": r4(poisson_ge(mu3 * ub, 1) - poisson_ge(mu3, 1)) if (ub is not None and mu3 > 0) else None,
            "ceil_rung": ck,
            "ub_dp_no_ceiling": r4(poisson_ge(mu3, ck) - poisson_ge(mu3 * ub, ck)) if (ub is not None and ck is not None) else None,
            "vendor_snapshot_date": v["snap"] if vx else None,
            "vendor_idx_corner": r4(vx["ic"]) if vx else None, "vendor_idx_atb": r4(vx["ia"]) if vx else None,
            "vendor_idx_flat": r4(vx["fl"]) if vx else None, "vendor_log_idx_zone": r4(vlz)},
        "context": {"injury_status": r["inj"], "projected_minutes": r4(r["pm"]), "forecast_generated": r["fg"]},
        "flags": flags, "applies_to": list(PLAYER_APPLIES),
        "promoted": False, "action": "NONE", "leg_adjust_pp": 0.0, "max_stake_change_usd": 0.0,
        "notes": PLAYER_NOTE}


def game_row(r, vendor, now_utc):
    """r is the first stage-B row of a home-team player in that game."""
    f = r["f"]
    OD, TD = r["OD"] or {}, r["TD"] or {}
    dh = day_diff(r["slate"], TD.get("last"))
    d_opp = f["d_opp"] if f["d_opp"] is not None else 99
    stale = d_opp > STALE_DAYS or (dh if dh is not None else 99) > STALE_DAYS
    thin = (OD.get("n") or 0) < MIN_GAMES or (TD.get("n") or 0) < MIN_GAMES
    va, vh = vendor.get(r["opp"]), vendor.get(r["t"])
    v_ok = va is not None and vh is not None and r["slate"] > va["snap"]
    L = r["L"]
    flags = []
    if not thin and f["game_xtf"] is not None and f["game_xtf"] >= H2_CUT:
        flags.append("H2_GAME")
    if stale:
        flags.append("STALE_DEF_WINDOW")
    dates = [x for x in (OD.get("last"), TD.get("last")) if x is not None]
    return {
        "schema_version": SCHEMA, "row_type": "game", "generated_at_utc": now_utc, "sport": "NBA",
        "slate_date": r["slate"], "espn_event_id": r["g"], "tip_utc": r["dt"], "home": r["t"], "away": r["opp"],
        "kalshi_teams": kalshi_team(r["opp"]) + kalshi_team(r["t"]),
        "status": "THIN_SAMPLE" if thin else ("OK_STALE" if stale else "OK"),
        "feature_max_game_date": max(dates) if dates else None,
        "features": {
            "home_def_games_prior": TD.get("n") or 0, "away_def_games_prior": OD.get("n") or 0,
            "home_def_games_missing": f["miss_team"], "away_def_games_missing": f["miss_opp"],
            "home_def_3freq_dev": r4(f["own_dev3"]),
            "away_def_3freq_dev": r4(f["ix"]["dev3"]) if f["ix"] else None,
            "lg_3_freq": r4((L["c3a"] + L["ab3a"]) / L["fga"]) if L["fga"] > 0 else None,
            "game_xtf": r4(f["game_xtf"]),
            "vendor_snapshot_date": va["snap"] if v_ok else None,
            "vendor_game_xtf": r4((va["a3f"] - va["lg_a3f"]) + (vh["a3f"] - vh["lg_a3f"])) if v_ok else None},
        "flags": flags, "applies_to": list(GAME_APPLIES),
        "promoted": False, "action": "NONE", "leg_adjust_pp": 0.0, "max_stake_change_usd": 0.0,
        "notes": GAME_NOTE}


def stage_c(state_rows, vendor_rows, now_utc):
    vendor = {v["team"]: v for v in vendor_rows}
    slate = [r for r in state_rows if r.get("tg") == 1 and "f" in r]
    rows = [player_row(r, vendor, now_utc) for r in slate]
    first_home = {}
    for r in slate:
        if r["ha"] == "home" and r["g"] not in first_home:
            first_home[r["g"]] = r
    rows += [game_row(first_home[g], vendor, now_utc) for g in sorted(first_home)]
    return rows


# ----------------------------------------------------------------- stage D
def h1_leg(player, side, rung, ask, bid):
    """CLA-142 hypothesis H1, leg level. Logged only; never changes a leg."""
    if player is None or player["status"] not in ("OK", "OK_STALE"):
        return False
    return (side == "yes" and rung == 1 and 0.90 <= ask < 0.93 and (ask - bid) < 0.05
            and "H1_PLAYER" in player["flags"] and "LISTED_OUT" not in player["flags"])


def bp59_blocked(side, ask, bid):
    """Mirror of gate rule BP-59: a KXNBA3PT NO leg at 80c or more is refused."""
    return side == "no" and (ask >= 0.80 or (ask + bid) / 2 >= 0.80)


def zone_class(player):
    if player is None or player["status"] not in ("OK", "OK_STALE"):
        return "NA"
    lz = player["features"]["log_idx_zone"]
    if lz is None:
        return "NA"
    return "HI" if lz >= ZONE_CUT else ("LO" if lz <= -ZONE_CUT else "MID")


def leg_rows(shadow_rows, quotes, slate, now_utc):
    """Latest quote per leg joined to the player row on event id + Kalshi prefix."""
    players = {r["espn_event_id"] + "|" + r["kalshi_player_prefix"]: r
               for r in shadow_rows if r.get("row_type") == "player"}
    latest = {}
    for q in quotes:
        if q["leg"] not in latest or q["logged_at"] > latest[q["leg"]]["logged_at"]:
            latest[q["leg"]] = q
    out = []
    for leg in sorted(latest):
        q = latest[leg]
        tk = q["ticker"].split("-")
        pfx = "".join(c for c in tk[2] if not c.isdigit())
        p = players.get(q["game_id"] + "|" + pfx)
        out.append({
            "schema_version": LEG_SCHEMA, "generated_at_utc": now_utc, "sport": "NBA", "slate_date": slate,
            "ticker": q["ticker"], "series": tk[0], "side": q["side"], "rung": q["threshold"],
            "espn_event_id": q["game_id"], "player_name": q["player"], "kalshi_player_prefix": pfx,
            "tip_local": q["tip"], "quote_logged_at": q["logged_at"], "quote_before_tip": q["logged_at"] < q["tip"],
            "ask": q["ask"], "bid": q["bid"], "width": r4(q["ask"] - q["bid"]), "cal_p": q.get("cal_p"),
            "model_p": q.get("model_p"), "is_prot": False,
            "prot_twin_ticker": "KXNBA3PTPROT-" + "-".join(tk[1:]), "prot_ask": None,
            "joined": p is not None, "status": p["status"] if p else "NO_ROW",
            "log_idx_zone": p["features"]["log_idx_zone"] if p else None, "zone_class": zone_class(p),
            "player_flags": p["flags"] if p else [],
            "flag_h1": h1_leg(p, q["side"], q["threshold"], q["ask"], q["bid"]),
            "bp59_blocked": bp59_blocked(q["side"], q["ask"], q["bid"]),
            "promoted": False, "action": "NONE", "gate_decision_changed": False,
            "max_stake_change_usd": 0.0, "result": None})
    return out


# ----------------------------------------------------------------- validation
def validate(row):
    """Return a list of problems; empty means the row is safe to append."""
    bad = []
    if row.get("schema_version") not in (SCHEMA, LEG_SCHEMA):
        bad.append("schema_version")
    if row.get("promoted") is not False or row.get("action") != "NONE":
        bad.append("shadow rows must not be actionable")
    if row.get("max_stake_change_usd") != 0.0:
        bad.append("stake change must be $0.00")
    if row.get("schema_version") == SCHEMA:
        fm = row.get("feature_max_game_date")
        if fm is not None and not fm < row["slate_date"]:
            bad.append("feature date not before slate date (look-ahead)")
        feats = row.get("features") or {}
        snap = feats.get("vendor_snapshot_date")
        if snap is not None and not row["slate_date"] > snap:
            bad.append("vendor snapshot used on or before its own date")
        if any("acc" in k or "pct" in k for k in feats):
            bad.append("accuracy-allowed fields are banned (CLA-142 section 9)")
    return bad


# ----------------------------------------------------------------- IO / CLI
def read_jsonl(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")


def approx_equal(a, b, tol=1e-9, skip=("generated_at_utc",)):
    if isinstance(a, dict) and isinstance(b, dict):
        keys = (set(a) | set(b)) - set(skip)
        return all(approx_equal(a.get(k), b.get(k), tol, skip) for k in keys)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(approx_equal(x, y, tol, skip) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol
    return a == b


def selftest(here):
    t = os.path.join(here, "tests")
    with open(os.path.join(t, "fixture_summary.json"), encoding="utf-8") as fh:
        got_a = [stage_a(json.load(fh))]
    inputs = read_jsonl(os.path.join(t, "fixture_stage_b_inputs.jsonl"))
    games = [r for r in inputs if "players" in r]
    sched = [r for r in inputs if "sc" in r]
    targets = [r for r in inputs if "tg" in r]
    vendor = [r for r in inputs if "vd" in r]
    got_b = stage_b(games, sched, targets)
    got_c = stage_c(got_b, vendor, "selftest")
    checks = [("stage A", got_a, read_jsonl(os.path.join(t, "expected_stage_a.jsonl"))),
              ("stage B", got_b, read_jsonl(os.path.join(t, "expected_stage_b.jsonl"))),
              ("stage C", got_c, read_jsonl(os.path.join(t, "expected_stage_c.jsonl")))]
    ok = True
    for name, got, want in checks:
        same = approx_equal(got, want)
        ok = ok and same
        print(f"{name}: {'match' if same else 'MISMATCH'} ({len(got)} rows vs {len(want)} expected)")
    problems = [p for r in got_c for p in validate(r)]
    print(f"validate: {len(problems)} problems")
    return 0 if ok and not problems else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="NBA-05 zone allowance shadow feed (shadow only)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--summaries", default="data/raw/nba_v2/summary/*.json")
    ap.add_argument("--sched", help="JSONL of {sc, id, dt, tm} rows")
    ap.add_argument("--targets", help="JSONL of slate targets (tg=1)")
    ap.add_argument("--vendor", help="JSONL of vendor team rows (optional)")
    ap.add_argument("--out", help="shadow JSONL to write")
    a = ap.parse_args(argv)
    here = os.path.dirname(os.path.abspath(__file__))
    if a.selftest:
        return selftest(here)
    if not (a.sched and a.targets and a.out):
        ap.error("--sched, --targets and --out are required unless --selftest")
    games = []
    for path in sorted(glob.glob(a.summaries)):
        try:
            with open(path, encoding="utf-8") as fh:
                games.append(stage_a(json.load(fh)))
        except (ValueError, KeyError, IndexError) as exc:
            print(f"skip {path}: {exc}", file=sys.stderr)
    state = stage_b(games, read_jsonl(a.sched), read_jsonl(a.targets))
    now = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = stage_c(state, read_jsonl(a.vendor) if a.vendor else [], now)
    bad = [(r.get("player_name") or r.get("kalshi_teams"), p) for r in rows for p in validate(r)]
    if bad:
        print(f"refusing to write: {bad[:5]}", file=sys.stderr)
        return 2
    write_jsonl(a.out, rows)
    print(f"wrote {len(rows)} rows to {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
