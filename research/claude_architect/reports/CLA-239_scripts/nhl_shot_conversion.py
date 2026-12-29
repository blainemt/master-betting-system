#!/usr/bin/env python3
"""CLA-239 shadow prototype: NHL shot-attempt-to-SOG conversion (catalog item NHL-01).

STATUS: this file was written on 2026-12-27 as a line-by-line port of the four jq
stage programs beside it (stage_a_shot_events.jq ... stage_d_leg_flags.jq). The jq
programs ran on real data; THIS PYTHON FILE HAS NOT BEEN EXECUTED (python3 is
refused in the research worker session). Run `python3 nhl_shot_conversion.py
--selftest` and `python3 -m unittest test_nhl_shot_conversion -v` before any use;
both compare against the jq outputs saved in tests/.

Reads JSON / JSONL files only. Opens no database, writes only to the path given
with --out (default: stdout). Research output: it never changes a bet.

Stages
  a  NHL play-by-play game JSON  -> one game row with per-skater SOG / missed /
     opponent-blocked / teammate-blocked attempts (shootouts excluded)
  b  game rows + prior-season rows + box rows + slate targets -> one row per
     target with sums over strictly earlier dates and derived features
  c  stage-b rows + production pmf rows -> shadow rows (schema cla239.nhl01.v1)
  d  shadow rows + forward-tracker leg rows -> leg rows (cla239.nhl01.leg.v1)
"""
from __future__ import annotations

import argparse
import json
import math
import os
import string
import sys
from datetime import date

SCHEMA_PLAYER = "cla239.nhl01.v1"
SCHEMA_LEG = "cla239.nhl01.leg.v1"

# 2025-26 position priors (forwards / defence), from CLA-149.
POS_PRIOR = {
    "F": {"sog": 1.685, "att": 3.301, "blk": 0.2205, "mis": 0.2690},
    "D": {"sog": 1.273, "att": 3.113, "blk": 0.365, "mis": 0.2261},
}
K_RATE, K_ATT, K_BLK, K_MIS = 15, 8, 400, 800      # shrinkage for the count model
K_PRIOR_G, K_PRIOR_BLK, K_PRIOR_MIS = 20, 150, 300  # shrinkage inside the priors
K_OPP_BLOCK, K_OPP_SOG = 600, 10
NB_SIZE = 15
CR_LO, CR_HI, VOL_HI = 0.986, 1.030, 2.4            # fold-1 terciles from CLA-149
RB_LO, RB_HI = 0.987, 1.028
KALSHI_CODE = {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"}
SHOT_TYPES = ("shot-on-goal", "goal", "missed-shot", "blocked-shot")
KNOWN_FLAGS = {
    "LOWCONV_CEILING", "HICONV_FLOOR", "OPP_BLOCK_HI", "OPP_BLOCK_LO", "TWIN_PROD_SPLIT",
    "NO_PROD_PMF", "MISSING_TEAM_GAMES", "MISSING_OPP_GAMES", "TEAM_CHANGED", "STALE_PLAYER_WINDOW",
}
STATUSES = {"OK", "OK_STALE", "THIN_SAMPLE", "NO_HISTORY"}
_LOWER = str.maketrans(string.ascii_uppercase, string.ascii_lowercase)


# ----------------------------------------------------------------- helpers
def r4(x):
    """jq `round` is half away from zero; Python round() is half to even."""
    if x is None:
        return None
    v = x * 10000
    return (math.floor(v + 0.5) if v >= 0 else -math.floor(-v + 0.5)) / 10000


def pkey(name):
    """Lower-case ASCII letters only (matches jq ascii_downcase | gsub("[^a-z]"; ""))."""
    return "".join(ch for ch in (name or "").translate(_LOWER) if "a" <= ch <= "z")


def kalshi_code(team):
    return KALSHI_CODE.get(team, team)


def days_between(a, b):
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def nb_pmf(mean, size=NB_SIZE, n=30):
    q0 = size / (size + mean)
    q1 = mean / (size + mean)
    p = math.exp(math.log(q0) * size)
    out = []
    for x in range(n):
        out.append(p)
        p = p * (x + size) / (x + 1) * q1
    return out


def p_ge(pmf, k):
    """P(S >= k); left-to-right sum, the same order as jq `add`."""
    s = 0
    for v in pmf[:k]:
        s = s + v
    return 1 - s


# ----------------------------------------------------------------- stage A
def stage_a(game):
    """One NHL play-by-play payload -> one game row. SOG = saved shots + goals."""
    hid = game["homeTeam"]["id"]
    h, a = game["homeTeam"]["abbrev"], game["awayTeam"]["abbrev"]
    roster = {}
    for r in game["rosterSpots"]:
        pc = r.get("positionCode")
        roster[str(r["playerId"])] = {
            "id": str(r["playerId"]),
            "nm": r["firstName"]["default"] + " " + r["lastName"]["default"],
            "t": h if r["teamId"] == hid else a,
            "pos": "G" if pc == "G" else ("D" if pc == "D" else "F"),
            "s": 0, "m": 0, "b": 0, "tb": 0, "g": 0, "so": 0,
        }
    unk = so_ev = 0
    for e in game.get("plays", []):
        ty = e.get("typeDescKey")
        if ty not in SHOT_TYPES:
            continue
        d = e.get("details") or {}
        k = str(d.get("shootingPlayerId") or d.get("scoringPlayerId") or 0)
        if (e.get("periodDescriptor") or {}).get("periodType") == "SO":
            so_ev += 1                       # shootout attempts are never shots on goal
            if k in roster:
                roster[k]["so"] += 1
        elif k not in roster:
            unk += 1
        elif ty == "shot-on-goal":
            roster[k]["s"] += 1
        elif ty == "goal":
            roster[k]["s"] += 1
            roster[k]["g"] += 1
        elif ty == "missed-shot":
            roster[k]["m"] += 1
        elif d.get("reason") == "teammate-blocked":
            roster[k]["tb"] += 1             # not an opponent block (8.3% of blocked events)
        else:
            roster[k]["b"] += 1
    return {
        "ga": 1, "g": str(game["id"]), "d": game["gameDate"], "start": game.get("startTimeUTC"),
        "st": game.get("gameState"), "gt": game.get("gameType"), "h": h, "a": a,
        "unk": unk, "so_ev": so_ev,
        "P": [p for p in roster.values() if p["pos"] != "G"],
    }


# ----------------------------------------------------------------- stage B
def _feat(pos, p, mp, ot, lg):
    q = POS_PRIOR["D" if pos == "D" else "F"]
    m0 = mp or [0, 0, 0, 0, 0]               # [gp, sog, missed, blocked, attempts]
    A = p["s"] + p["m"] + p["b"] + p["tb"]
    B = p["b"] + p["tb"]                     # player side: every blocked attempt
    r0 = (m0[1] + K_PRIOR_G * q["sog"]) / (m0[0] + K_PRIOR_G)
    a0 = (m0[4] + K_PRIOR_G * q["att"]) / (m0[0] + K_PRIOR_G)
    b0 = (m0[3] + K_PRIOR_BLK * q["blk"]) / (m0[4] + K_PRIOR_BLK)
    mm0 = (m0[2] + K_PRIOR_MIS * q["mis"]) / (m0[4] + K_PRIOR_MIS)
    lb = (K_RATE * r0 + p["s"]) / (K_RATE + p["n"])
    ah = (K_ATT * a0 + A) / (K_ATT + p["n"])
    bh = (K_BLK * b0 + B) / (K_BLK + A)
    mh = (K_MIS * mm0 + p["m"]) / (K_MIS + A)
    Lb = lg["b"] / (lg["s"] + lg["m"] + lg["b"] + lg["tb"]) if lg["n"] > 0 else None
    Ls = lg["s"] / lg["n"] if lg["n"] > 0 else None
    if Lb is not None and ot is not None:    # opponent side: opponent blocks only
        rb = ((ot["ba"] + K_OPP_BLOCK * Lb) / ((ot["sa"] + ot["ma"] + ot["ba"] + ot["tba"]) + K_OPP_BLOCK)) / Lb
    else:
        rb = 1
    if Ls is not None and ot is not None:
        rsa = ((ot["sa"] + K_OPP_SOG * Ls) / (ot["n"] + K_OPP_SOG)) / Ls
    else:
        rsa = 1
    b150 = (K_PRIOR_BLK * b0 + B) / (K_PRIOR_BLK + A)
    m300 = (K_PRIOR_MIS * mm0 + p["m"]) / (K_PRIOR_MIS + A)
    n10 = len(p["L"])
    return {
        "lb": lb, "ah": ah, "bh": bh, "mh": mh, "rb": rb, "rsa": rsa,
        "ld0": ah * (1 - bh - mh), "ld": ah * (1 - bh * rb - mh),
        "cr": (1 - b150 - m300) / (1 - q["blk"] - q["mis"]), "Lb": Lb, "A": A,
        "conv_raw": p["s"] / A if A > 0 else None, "blk_raw": p["b"] / A if A > 0 else None,
        "tmb_raw": p["tb"] / A if A > 0 else None, "mis_raw": p["m"] / A if A > 0 else None,
        "n10": n10,
        "s10": sum(x[0] for x in p["L"]) / n10 if n10 > 0 else None,
        "a10": sum(x[1] for x in p["L"]) / n10 if n10 > 0 else None,
    }


def _pz():
    return {"n": 0, "s": 0, "m": 0, "b": 0, "tb": 0, "L": [], "last": None, "t": None, "pos": None, "nm": None}


def _tz():
    return {"n": 0, "sf": 0, "mf": 0, "bf": 0, "tbf": 0, "sa": 0, "ma": 0, "ba": 0, "tba": 0, "last": None}


def _update(st, g):
    tm = {}
    for r in g["P"]:
        t = tm.setdefault(r["t"], {"s": 0, "m": 0, "b": 0, "tb": 0})
        for k in ("s", "m", "b", "tb"):
            t[k] += r[k]
    for r in g["P"]:
        p = st["P"].setdefault(r["id"], _pz())
        p["n"] += 1
        for k in ("s", "m", "b", "tb"):
            p[k] += r[k]
        p["L"] = (p["L"] + [[r["s"], r["s"] + r["m"] + r["b"] + r["tb"]]])[-10:]
        p["last"], p["t"], p["pos"], p["nm"] = g["d"], r["t"], r["pos"], r["nm"]
    zero = {"s": 0, "m": 0, "b": 0, "tb": 0}
    for own, opp in ((g["h"], g["a"]), (g["a"], g["h"])):
        f, ag = tm.get(own, zero), tm.get(opp, zero)
        T = st["T"].setdefault(own, _tz())
        T["n"] += 1
        T["sf"] += f["s"]; T["mf"] += f["m"]; T["bf"] += f["b"]; T["tbf"] += f["tb"]
        T["sa"] += ag["s"]; T["ma"] += ag["m"]; T["ba"] += ag["b"]; T["tba"] += ag["tb"]
        T["last"] = g["d"]
        L = st["L"]
        L["n"] += 1
        L["s"] += f["s"]; L["m"] += f["m"]; L["b"] += f["b"]; L["tb"] += f["tb"]
    st["gmax"] = g["d"]


def stage_b(rows):
    """rows: mixed list of game rows (ga), prior-season rows (season), box rows (bx), targets (tg).

    Every output row uses only games dated strictly before the row's own date: all
    targets of a date are emitted before that date's games are folded into the state.
    """
    games = sorted((r for r in rows if r.get("ga") == 1), key=lambda r: (r["d"], r["g"]))
    by_date, on_disk = {}, set()
    for g in games:
        by_date.setdefault(g["d"], []).append(g)
        on_disk.add(g["g"])
    priors = {str(r["p"]): [r["gp"], r["s"], r["m"], r["b"], r["att"]] for r in rows if "season" in r}
    missing = sorted({(r["d"], r["t"], r["g"]) for r in rows if r.get("bx") == 1 and r["g"] not in on_disk})
    seen, targets = set(), []
    for r in rows:
        if r.get("bx") == 1 or "tg" in r:
            key = r["g"] + "|" + r["id"]
            if key in seen:
                continue                      # jq unique_by keeps the first row of a key
            seen.add(key)
            t = dict(r)
            t["tg"] = r.get("tg") or (2 if r["g"] not in on_disk else 3)
            t["_key"] = key
            targets.append(t)
    targets.sort(key=lambda r: r["_key"])
    tg_by_date = {}
    for t in targets:
        tg_by_date.setdefault(t["d"], []).append(t)
    st = {"P": {}, "T": {}, "L": {"n": 0, "s": 0, "m": 0, "b": 0, "tb": 0}, "gmax": None}
    out = []
    for d in sorted(set(by_date) | set(tg_by_date)):
        for x in tg_by_date.get(d, []):
            p = st["P"].get(x["id"]) or _pz()
            pos = x.get("pos") or p["pos"] or "F"
            ot, tt = st["T"].get(x["opp"]), st["T"].get(x["t"])
            mp = priors.get(x["id"])
            out.append({
                "tg": x["tg"], "d": x["d"], "g": x["g"], "start": x.get("start"), "id": x["id"],
                "nm": p["nm"] or x.get("nm"), "t": x["t"], "opp": x["opp"], "ha": x.get("ha"), "pos": pos,
                "y": x.get("sog"), "c": [p["n"], p["s"], p["m"], p["b"], p["tb"]],
                "last": p["last"], "pt": p["t"], "mp": mp,
                "ot": dict(ot) if ot else None, "tt": dict(tt) if tt else None,
                "lg": dict(st["L"]), "gmax": st["gmax"],
                "miss_t": sum(1 for (md, mt, _g) in missing if mt == x["t"] and md < x["d"]),
                "miss_o": sum(1 for (md, mt, _g) in missing if mt == x["opp"] and md < x["d"]),
                "f": _feat(pos, p, mp, ot, st["L"]),
            })
        for g in by_date.get(d, []):
            _update(st, g)
    return out


# ----------------------------------------------------------------- stage C
def stage_c(rows):
    """rows: stage-b rows (have "f") plus production rows (have "sp": the SOG pmf)."""
    prod = {}
    for r in rows:
        if "sp" in r:
            prod[r["g"] + "|" + r["id"]] = {"sm": r.get("sm"), "sp": r["sp"],
                                            "gen": r.get("gen") or r.get("pgen"), "fa": r.get("fa")}
    out = []
    for b in rows:
        if "f" not in b:
            continue
        f = b["f"]
        pr = prod.get(b["g"] + "|" + b["id"])
        sp = pr["sp"] if pr else None
        tw = nb_pmf(f["ld"])
        R = []
        for k in range(1, 10):
            pp = p_ge(sp, k) if sp is not None else None
            pt = p_ge(tw, k)
            R.append({"k": k, "p_prod": pp, "p_twin": pt,
                      "p_blend": (0.5 * pp + 0.5 * pt) if pp is not None else pt,
                      "p_ref": pp if pp is not None else pt})
        fl = max((r for r in R if r["p_ref"] >= 0.90), key=lambda r: r["k"], default=None)
        ce = min((r for r in R if (1 - r["p_ref"]) >= 0.90), key=lambda r: r["k"], default=None)
        mp0 = (b["mp"] or [0])[0]
        if b["c"][0] == 0 and b["mp"] is None:
            status = "NO_HISTORY"
        elif b["c"][0] < 10 and mp0 < 20:
            status = "THIN_SAMPLE"
        elif b["miss_t"] > 0 or b["miss_o"] > 0 or (b["gmax"] is not None and days_between(b["gmax"], b["d"]) > 7):
            status = "OK_STALE"
        else:
            status = "OK"
        flags = []
        if f["cr"] < CR_LO:
            flags.append("LOWCONV_CEILING")
        if f["cr"] > CR_HI and f["lb"] >= VOL_HI:
            flags.append("HICONV_FLOOR")
        if f["rb"] > RB_HI:
            flags.append("OPP_BLOCK_HI")
        elif f["rb"] < RB_LO:
            flags.append("OPP_BLOCK_LO")
        if sp is not None and pr["sm"] >= 1 and abs(f["ld"] / pr["sm"] - 1) > 0.25:
            flags.append("TWIN_PROD_SPLIT")
        if sp is None:
            flags.append("NO_PROD_PMF")
        if b["miss_t"] > 0:
            flags.append("MISSING_TEAM_GAMES")
        if b["miss_o"] > 0:
            flags.append("MISSING_OPP_GAMES")
        if b["pt"] is not None and b["pt"] != b["t"]:
            flags.append("TEAM_CHANGED")
        if b["last"] is not None and days_between(b["last"], b["d"]) > 14:
            flags.append("STALE_PLAYER_WINDOW")
        away_first = (kalshi_code(b["t"]) + kalshi_code(b["opp"])) if b["ha"] == "away" \
            else (kalshi_code(b["opp"]) + kalshi_code(b["t"]))
        out.append({
            "schema_version": SCHEMA_PLAYER, "row_type": "player", "sport": "nhl",
            "slate_date": b["d"], "event_id": b["g"], "start_utc": b["start"],
            "team": b["t"], "opponent": b["opp"], "home_away": b["ha"], "kalshi_teams": away_first,
            "player_id": b["id"], "player_name": b["nm"], "player_key": pkey(b["nm"]), "position": b["pos"],
            "status": status, "feature_max_game_date": b["gmax"], "player_last_game": b["last"],
            "days_since_player_game": days_between(b["last"], b["d"]) if b["last"] is not None else None,
            "team_games_missing": b["miss_t"], "opp_games_missing": b["miss_o"],
            "prod_generated_utc": pr["gen"] if pr else None, "prod_features_asof": pr["fa"] if pr else None,
            "features": {
                "gp": b["c"][0], "sog": b["c"][1], "missed": b["c"][2], "blocked_by_opp": b["c"][3],
                "blocked_by_teammate": b["c"][4], "attempts": f["A"],
                "prior_gp": mp0, "prior_attempts": (b["mp"] or [0, 0, 0, 0, 0])[4],
                "sog_pg_roll": r4(f["lb"]), "att_pg": r4(f["ah"]), "blocked_share": r4(f["bh"]),
                "missed_share": r4(f["mh"]), "conv_raw": r4(f["conv_raw"]), "blocked_opp_raw": r4(f["blk_raw"]),
                "blocked_tm_raw": r4(f["tmb_raw"]), "missed_raw": r4(f["mis_raw"]), "conv_ratio": r4(f["cr"]),
                "opp_block_idx": r4(f["rb"]), "opp_sog_allowed_idx": r4(f["rsa"]), "lg_opp_block_rate": r4(f["Lb"]),
                "twin_mean_noopp": r4(f["ld0"]), "twin_mean": r4(f["ld"]), "games_l10": f["n10"],
                "sog_pg_l10": r4(f["s10"]), "att_pg_l10": r4(f["a10"]),
                "opp_games_prior": (b["ot"] or {"n": 0})["n"],
            },
            "sog": {
                "prod_mean": r4(pr["sm"]) if pr else None, "twin_mean": r4(f["ld"]),
                "ref": "prod" if sp is not None else "twin",
                "rungs": [{"k": r["k"], "p_prod": r4(r["p_prod"]), "p_twin": r4(r["p_twin"]),
                           "p_blend": r4(r["p_blend"])} for r in R],
                "yes_floor90": {"k": fl["k"], "p_ref": r4(fl["p_ref"]), "p_blend": r4(fl["p_blend"])} if fl else None,
                "no_ceil90": {"k": ce["k"], "dabble_line": ce["k"] - 0.5, "p_ref": r4(1 - ce["p_ref"]),
                              "p_blend": r4(1 - ce["p_blend"])} if ce else None,
            },
            "flags": flags,
            "advisory": {"no_ceiling": "CAUTION" if "LOWCONV_CEILING" in flags else "NEUTRAL",
                         "yes_floor": "PREFER" if "HICONV_FLOOR" in flags else "NEUTRAL"},
            "applies_to": ["dabble:player_shots_on_goal", "audit:KXNHLPTS"],
            "promoted": False, "action": "NONE", "leg_adjust_pp": 0.0, "max_stake_change_usd": 0.0,
            "outcome_sog": b["y"],
        })
    return out


# ----------------------------------------------------------------- stage D
def stage_d(rows):
    """rows: shadow player rows plus forward-tracker rows (have "ticker"). Latest quote per leg."""
    shadow = {kalshi_code(r["team"]) + "|" + r["player_key"]: r for r in rows if r.get("row_type") == "player"}
    latest = {}
    for l in rows:
        if "ticker" in l and (l["leg"] not in latest or l["logged_at"] >= latest[l["leg"]]["logged_at"]):
            latest[l["leg"]] = l
    out = []
    for leg in sorted(latest):
        l = latest[leg]
        s = shadow.get(kalshi_code(l["team"]) + "|" + pkey(l["player"]))
        cr = s["features"]["conv_ratio"] if s else None
        ask, bid = l.get("ask"), l.get("bid")
        out.append({
            "schema_version": SCHEMA_LEG, "sport": "nhl", "slate_date": l["tip"][0:10], "ticker": l["ticker"],
            "series": l["ticker"].split("-")[0], "side": l["side"], "rung": l.get("threshold"),
            "market": l.get("market"), "player_name": l["player"], "team": l["team"], "tip_local": l["tip"],
            "quote_logged_at": l["logged_at"], "quote_before_tip": l["logged_at"] < l["tip"],
            "ask": ask, "bid": bid,
            "width": (math.floor((ask - bid) * 100 + 0.5) / 100) if ask is not None and bid is not None else None,
            "cal_p": l.get("cal_p"), "model_p": l.get("model_p"), "is_prot": "PROT" in l["ticker"],
            "joined": s is not None, "event_id": s["event_id"] if s else None,
            "player_id": s["player_id"] if s else None, "status": s["status"] if s else "NO_SHADOW_ROW",
            "conv_ratio": cr, "opp_block_idx": s["features"]["opp_block_idx"] if s else None,
            "sog_prod_mean": s["sog"]["prod_mean"] if s else None,
            "sog_twin_mean": s["sog"]["twin_mean"] if s else None,
            "player_flags": s["flags"] if s else [],
            "conv_class": "NA" if s is None else ("LO" if cr < CR_LO else ("HI" if cr > CR_HI else "MID")),
            "flag_applies": False, "promoted": False, "action": "NONE", "gate_decision_changed": False,
            "leg_adjust_pp": 0.0, "max_stake_change_usd": 0.0, "result": None,
        })
    return out


# ----------------------------------------------------------------- validation
PLAYER_KEYS = [
    "schema_version", "row_type", "sport", "slate_date", "event_id", "start_utc", "team", "opponent",
    "home_away", "kalshi_teams", "player_id", "player_name", "player_key", "position", "status",
    "feature_max_game_date", "player_last_game", "days_since_player_game", "team_games_missing",
    "opp_games_missing", "prod_generated_utc", "prod_features_asof", "features", "sog", "flags", "advisory",
    "applies_to", "promoted", "action", "leg_adjust_pp", "max_stake_change_usd", "outcome_sog",
]


def validate_player_row(row):
    """Return a list of problems; an empty list means a consumer may read the row."""
    bad = []
    if list(row.keys()) != PLAYER_KEYS:
        bad.append("key set or order differs from the schema")
    if row.get("schema_version") != SCHEMA_PLAYER:
        bad.append("schema_version")
    if row.get("status") not in STATUSES:
        bad.append("status")
    if not set(row.get("flags", [])) <= KNOWN_FLAGS:
        bad.append("unknown flag")
    if row.get("promoted") is not False or row.get("action") != "NONE":
        bad.append("shadow rows must not carry an action")
    if row.get("leg_adjust_pp") != 0 or row.get("max_stake_change_usd") != 0:
        bad.append("shadow rows must not carry an adjustment or a stake change")
    fmax = row.get("feature_max_game_date")
    if fmax is not None and not fmax < row.get("slate_date", ""):
        bad.append("features use a game on or after the slate date")
    gen, start = row.get("prod_generated_utc"), row.get("start_utc")
    if row.get("outcome_sog") is None and gen and start and not gen[:19] < start[:19]:
        bad.append("production forecast stamped at or after puck drop")
    rungs = (row.get("sog") or {}).get("rungs") or []
    if [r["k"] for r in rungs] != list(range(1, 10)):
        bad.append("rungs must be 1..9")
    if any(rungs[i]["p_twin"] > rungs[i - 1]["p_twin"] for i in range(1, len(rungs))):
        bad.append("rung probabilities must not increase")
    return bad


# ----------------------------------------------------------------- CLI
def _read(paths):
    rows = []
    for p in paths:
        with open(p, encoding="utf-8") as fh:
            text = fh.read()
        try:
            obj = json.loads(text)
            rows.extend(obj if isinstance(obj, list) else [obj])
        except json.JSONDecodeError:
            rows.extend(json.loads(line) for line in text.splitlines() if line.strip())
    return rows


def _close(a, b, tol=1e-9):
    if isinstance(a, float) or isinstance(b, float):
        return a is not None and b is not None and abs(a - b) <= tol
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_close(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_close(x, y, tol) for x, y in zip(a, b))
    return a == b


def selftest(test_dir):
    j = lambda name: os.path.join(test_dir, name)
    checks = [
        ("stage a", [stage_a(_read([j("fixture_pbp_game.json")])[0])], _read([j("expected_stage_a.jsonl")])),
        ("stage b", stage_b(_read([j("fixture_stage_b_inputs.jsonl")])), _read([j("expected_stage_b.jsonl")])),
        ("stage b + future games", stage_b(_read([j("fixture_stage_b_inputs.jsonl"), j("fixture_future_games.jsonl")])),
         _read([j("expected_stage_b_future.jsonl")])),
        ("stage c", stage_c(_read([j("expected_stage_b.jsonl"), j("fixture_stage_b_inputs.jsonl")])),
         _read([j("expected_stage_c.jsonl")])),
        ("stage d", stage_d(_read([j("expected_stage_c.jsonl"), j("fixture_legs.jsonl")])),
         _read([j("expected_stage_d.jsonl")])),
    ]
    ok = True
    for name, got, want in checks:
        same = _close(got, want)
        ok = ok and same
        print(("PASS " if same else "FAIL ") + name + f" ({len(got)} rows vs {len(want)})")
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stage", choices=["a", "b", "c", "d"])
    ap.add_argument("--inputs", nargs="*", default=[])
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests"))
    rows = _read(a.inputs)
    result = {"a": lambda: [stage_a(g) for g in rows], "b": lambda: stage_b(rows),
              "c": lambda: stage_c(rows), "d": lambda: stage_d(rows)}[a.stage]()
    fh = open(a.out, "w", encoding="utf-8") if a.out else sys.stdout
    for r in result:
        fh.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    if a.out:
        fh.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
