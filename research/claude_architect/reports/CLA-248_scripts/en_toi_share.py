#!/usr/bin/env python3
"""CLA-248 / NHL-10: empty-net time-on-ice share shadow prototype (Python port).

STATUS: this module has NOT been executed in the research runner (python3 is
refused there). The jq stage files beside it are the reference implementation
and produced every number in the CLA-248 report:

    stage1_states.jq       play-by-play  -> pulled-goalie states per game
    stage1b_box_states.jq  box score     -> goalie-TOI seconds, empty-net goals
    stage2_asof.jq         games + boxes + cutoff -> as-of state rows
    stage3_shadow.jq       state + forecast + schedule + odds -> shadow rows
    stage4a_legs.jq        shadow rows + priced legs -> leg rows
    stage4b_postmortem.jq  leg rows + stage 1 + stage 1b -> flip tags

This port mirrors stages 1 to 3 expression for expression. annotate_leg and
postmortem_leg were written from a prose specification before stages 4a and 4b
were saved; postmortem_leg was then aligned by hand to the stage 4b precedence
and field list. The ESPN stages (1c, 4c) are not ported.
test_en_toi_share.py asserts equality with the jq outputs saved under tests/.
Run the tests before trusting any output of this file.

Safety: research / shadow only. Reads JSON files and writes only to --out (or
stdout). It never opens SQLite (database-looking paths are refused), never
places bets, never creates or accepts RFQs and never touches production code.
Every output row carries applied=false, weight=0, stake_usd_change=0.

Standard library only.
"""

from __future__ import annotations

import argparse
import glob
import json
import math
import re
import sys
from datetime import datetime, timezone

SCHEMA_STATE = "cla248.state.v1"
SCHEMA_SHADOW = "cla248.nhl10.v1"
SCHEMA_LEG = "cla248.nhl10.leg.v1"
SCHEMA_PM = "cla248.nhl10.pm.v1"

# Frozen constants (CLA-158): share of skater points / shots recorded in each
# pulled-goalie state before 2026-11-01, and the two prior weights.
CONST = {"kp_eo": 0.0454, "kp_xo": 0.0339, "ks_eo": 0.0061, "ks_xo": 0.0256,
         "w_ev": 20, "w_g": 10}

TEAM_MAP = {"LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL", "UTAH": "UTA"}
SERIES_MARKET = {"KXNHLPTS": "points", "KXNHLGOAL": "goals", "KXNHLAST": "assists"}

# Measured base rates (CLA-158 section 6.1 and 5.3). Information only: they are
# already inside the ask and must not be subtracted from an anchored price.
FLIP_BASE_NO_POINTS = {1: 0.0145, 2: 0.0157, 3: 0.0331}
FLIP_BASE_YES_POINTS_1 = 0.039

_DB_SUFFIXES = (".db", ".sqlite", ".sqlite3", "-wal", "-shm")

_ID_KEYS = ("winningPlayerId", "losingPlayerId", "hittingPlayerId",
            "hitteePlayerId", "shootingPlayerId", "blockingPlayerId",
            "playerId", "scoringPlayerId", "assist1PlayerId",
            "assist2PlayerId", "committedByPlayerId", "drawnByPlayerId")


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------

def _alt(value, default):
    """jq `value // default`: null and false fall through to the default."""
    return default if value is None or value is False else value


def _dig(obj, *keys):
    for key in keys:
        if not isinstance(obj, dict):
            return None
        obj = obj.get(key)
    return obj


def _jq_str(value):
    """jq `tostring` for the id values used here."""
    return "null" if value is None else str(value)


def _refuse_db(path):
    if str(path).lower().endswith(_DB_SUFFIXES):
        raise ValueError("refusing to open a database file: %s" % path)


def iter_json_values(text):
    """Yield every JSON value of a concatenated stream (JSONL or pretty)."""
    decoder = json.JSONDecoder()
    i, n = 0, len(text)
    while True:
        while i < n and text[i].isspace():
            i += 1
        if i >= n:
            return
        value, i = decoder.raw_decode(text, i)
        yield value


def read_json_stream(path):
    _refuse_db(path)
    with open(path, "r", encoding="utf-8") as handle:
        return list(iter_json_values(handle.read()))


def read_many(patterns):
    values = []
    for pattern in patterns:
        paths = sorted(glob.glob(pattern)) or [pattern]
        for path in paths:
            values.extend(read_json_stream(path))
    return values


def write_rows(rows, out_path=None):
    lines = "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows)
    if out_path is None:
        sys.stdout.write(lines)
        return
    _refuse_db(out_path)
    with open(out_path, "w", encoding="utf-8") as handle:
        handle.write(lines)


def mmss_to_sec(text):
    parts = text.split(":")
    return int(parts[0]) * 60 + int(parts[1])


def tc(code):
    """Map book / ESPN team codes to NHL abbreviations."""
    return TEAM_MAP.get(code, code)


def norm_name(name):
    """Letters-only lowercase join key for a player name."""
    return re.sub("[^a-z]", "", (name or "").lower())


# --------------------------------------------------------------------------
# stage 1: play-by-play -> pulled-goalie states
# --------------------------------------------------------------------------

def stage1_game(g):
    """One NHL play-by-play game -> state row (mirror of stage1_states.jq).

    situationCode digits: away goalie, away skaters, home skaters, home goalie.
    A skater is in `eo` (EN-for) when the opposing goalie digit is 0 and in
    `xo` (six-on-five) when the own goalie digit is 0. Shootout plays are
    dropped. Seconds hold each play's code until the next play of the period.
    """
    home_id = g["homeTeam"]["id"]
    roster = {}
    for spot in g.get("rosterSpots", []):
        roster[_jq_str(spot["playerId"])] = {
            "s": "h" if spot["teamId"] == home_id else "a",
            "pos": spot.get("positionCode"),
        }

    plays = []
    for play in g.get("plays", []):
        desc = play.get("periodDescriptor") or {}
        if desc.get("periodType") == "SO":
            continue
        number = desc.get("number")
        plays.append({
            "pn": number,
            "t": (number - 1) * 1200 + mmss_to_sec(play["timeInPeriod"]),
            "sc": _alt(play.get("situationCode"), "1551"),
            "ty": play.get("typeDescKey"),
            "d": _alt(play.get("details"), {}),
        })

    # score entering each play
    hsc = asc = 0
    q = []
    for play in plays:
        row = dict(play)
        row["hsc"], row["asc"] = hsc, asc
        q.append(row)
        if play["ty"] == "goal":
            hsc = _alt(play["d"].get("homeScore"), hsc)
            asc = _alt(play["d"].get("awayScore"), asc)

    acc = {}

    def bump(pid, key):
        slot = acc.setdefault(pid, {})
        slot[key] = slot.get(key, 0) + 1

    for x in q:
        away_pulled = x["sc"][0:1] == "0"
        home_pulled = x["sc"][3:4] == "0"
        third = x["pn"] == 3
        d = x["d"]
        scorer = _jq_str(d.get("scoringPlayerId"))
        assist1 = _jq_str(d.get("assist1PlayerId"))
        assist2 = _jq_str(d.get("assist2PlayerId"))
        shooter = _jq_str(d.get("shootingPlayerId"))
        for key in _ID_KEYS:
            if d.get(key) is None:
                continue
            pid = _jq_str(d[key])
            side = _alt((roster.get(pid) or {}).get("s"), "x")
            eo = (side == "h" and away_pulled) or (side == "a" and home_pulled)
            xo = (side == "h" and home_pulled) or (side == "a" and away_pulled)
            lead = (x["hsc"] - x["asc"]) if side == "h" else (x["asc"] - x["hsc"])
            bump(pid, "ev")
            if eo:
                bump(pid, "eo")
            if xo:
                bump(pid, "xo")
            if eo and third and lead > 0:
                bump(pid, "eoL")
            if xo and third and lead < 0:
                bump(pid, "xoL")
            if x["ty"] == "goal" and scorer == pid:
                bump(pid, "g")
                bump(pid, "s")
                if eo:
                    bump(pid, "g_eo")
                    bump(pid, "s_eo")
                if xo:
                    bump(pid, "g_xo")
                    bump(pid, "s_xo")
            if x["ty"] == "goal" and (assist1 == pid or assist2 == pid):
                bump(pid, "a")
                if eo:
                    bump(pid, "a_eo")
                if xo:
                    bump(pid, "a_xo")
            if x["ty"] == "shot-on-goal" and shooter == pid:
                bump(pid, "s")
                if eo:
                    bump(pid, "s_eo")
                if xo:
                    bump(pid, "s_xo")

    secs = {"apA": 0, "hpA": 0, "apL": 0, "hpL": 0}
    for i, x in enumerate(q):
        nxt = q[i + 1] if i + 1 < len(q) else None
        dur = (nxt["t"] - x["t"]) if (nxt is not None and nxt["pn"] == x["pn"]) else 0
        if x["sc"][0:1] == "0":
            secs["apA"] += dur
            if x["pn"] == 3 and x["asc"] < x["hsc"]:
                secs["apL"] += dur
        if x["sc"][3:4] == "0":
            secs["hpA"] += dur
            if x["pn"] == 3 and x["hsc"] < x["asc"]:
                secs["hpL"] += dur

    at55 = [x for x in q if x["t"] <= 3300]
    goals = [x for x in q if x["ty"] == "goal"]
    last_goal = goals[-1]["d"] if goals else {}
    all_plays = g.get("plays", [])
    lpt = _dig(all_plays[-1], "periodDescriptor", "periodType") if all_plays else None

    players = []
    for key, val in roster.items():
        if val["pos"] == "G":
            continue
        row = {"p": int(key), "sd": val["s"], "pos": val["pos"]}
        row.update(acc.get(key, {}))
        players.append(row)

    return {
        "id": g.get("id"),
        "d": g.get("gameDate"),
        "h": g["homeTeam"]["abbrev"],
        "a": g["awayTeam"]["abbrev"],
        "hg": _alt(last_goal.get("homeScore"), 0),
        "ag": _alt(last_goal.get("awayScore"), 0),
        "lpt": lpt,
        "m55": [at55[-1]["hsc"], at55[-1]["asc"]] if at55 else [None, None],
        "S": secs,
        "P": players,
    }


# --------------------------------------------------------------------------
# stage 1b: box score -> goalie-TOI seconds and empty-net goals
# --------------------------------------------------------------------------

def stage1b_box(g):
    """One NHL box score -> box state row (mirror of stage1b_box_states.jq).

    Own-goalie-pulled seconds = game length - sum of that team's goalie TOI,
    game length = max(3600, both goalie sums). Empty-net goals for = own
    skater goals - opposing goalies' goals against.
    """
    def side(team):
        skaters = list(team.get("forwards", [])) + list(team.get("defense", []))
        return {
            "gt": sum(mmss_to_sec(x["toi"]) for x in team["goalies"]),
            "ga": sum(x["goalsAgainst"] for x in team["goalies"]),
            "sg": sum(x["goals"] for x in skaters),
            "sk": [{"p": x["playerId"], "bn": _dig(x, "name", "default"),
                    "pos": x.get("position"), "toi": mmss_to_sec(x["toi"]),
                    "g": x.get("goals"), "a": x.get("assists"),
                    "sog": x.get("sog"), "pm": x.get("plusMinus")}
                   for x in skaters],
        }

    home = side(g["playerByGameStats"]["homeTeam"])
    away = side(g["playerByGameStats"]["awayTeam"])
    length = max(3600, home["gt"], away["gt"])
    return {
        "id": g.get("id"),
        "d": g.get("gameDate"),
        "st": g.get("startTimeUTC"),
        "h": g["homeTeam"]["abbrev"],
        "a": g["awayTeam"]["abbrev"],
        "hsc": g["homeTeam"].get("score"),
        "asc": g["awayTeam"].get("score"),
        "len": length,
        "B": {"hp": length - home["gt"], "ap": length - away["gt"],
              "heng": home["sg"] - away["ga"], "aeng": away["sg"] - home["ga"],
              "hsg": home["sg"], "asg": away["sg"]},
        "hsk": home["sk"],
        "ask": away["sk"],
    }


# --------------------------------------------------------------------------
# stage 2: as-of state (games strictly before the cutoff date)
# --------------------------------------------------------------------------

def _addo(base, add):
    out = dict(base)
    for key, value in add.items():
        out[key] = _alt(out.get(key), 0) + value
    return out


def _tsum(g, toi, sd):
    ps = [r for r in g["P"] if r["sd"] == sd]
    home = sd == "h"
    return {
        "Teo": sum(_alt(r.get("eo"), 0) for r in ps),
        "Txo": sum(_alt(r.get("xo"), 0) for r in ps),
        "Tev": sum(_alt(r.get("ev"), 0) for r in ps),
        "Ttoi": sum(_alt(toi.get(str(r["p"])), 0) for r in ps),
        "geo": sum(_alt(r.get("g_eo"), 0) for r in ps),
        "gxo": sum(_alt(r.get("g_xo"), 0) for r in ps),
        "seo": g["S"]["apA"] if home else g["S"]["hpA"],
        "sxo": g["S"]["hpA"] if home else g["S"]["apA"],
        "seoL": g["S"]["apL"] if home else g["S"]["hpL"],
        "sxoL": g["S"]["hpL"] if home else g["S"]["apL"],
    }


def stage2_asof(games, boxes, cutoff):
    """State rows (league, team, player) from games with date < cutoff.

    `games` are stage 1 rows, `boxes` stage 1b rows. Player sums come from
    play-by-play games only; team rows also carry box-only sums (`nb`, `bseo`,
    `bsxo`, `beng`, `benga`) so a game whose play-by-play has not arrived still
    updates the team context and shows up as staleness in stage 3.
    """
    box_by_id = {}
    for b in boxes:
        box_by_id[str(b["id"])] = b
    G = sorted([g for g in games if g["d"] < cutoff], key=lambda g: (g["d"], g["id"]))
    BG = sorted([b for b in box_by_id.values() if b["d"] < cutoff],
                key=lambda b: (b["d"], b["id"]))

    pl, tm, lg, meta = {}, {}, {}, {}
    for g in G:
        b = box_by_id.get(str(g["id"])) or {}
        toi = {}
        for s in list(b.get("hsk") or []) + list(b.get("ask") or []):
            toi[str(s["p"])] = s["toi"]
        h = _tsum(g, toi, "h")
        a = _tsum(g, toi, "a")
        for r in g["P"]:
            k = str(r["p"])
            t = h if r["sd"] == "h" else a
            pl[k] = _addo(pl.get(k, {}), {
                "n": 1, "toi": _alt(toi.get(k), 0),
                "ev": _alt(r.get("ev"), 0), "eo": _alt(r.get("eo"), 0),
                "xo": _alt(r.get("xo"), 0), "eoL": _alt(r.get("eoL"), 0),
                "xoL": _alt(r.get("xoL"), 0),
                "pe": _alt(r.get("g_eo"), 0) + _alt(r.get("a_eo"), 0),
                "px": _alt(r.get("g_xo"), 0) + _alt(r.get("a_xo"), 0),
                "se": _alt(r.get("s_eo"), 0), "sx": _alt(r.get("s_xo"), 0),
                "pts": _alt(r.get("g"), 0) + _alt(r.get("a"), 0),
                "s": _alt(r.get("s"), 0),
                "teo": t["Teo"], "txo": t["Txo"], "tev": t["Tev"],
                "ttoi": t["Ttoi"], "tseo": t["seo"], "tsxo": t["sxo"],
            })
            meta[k] = {"tm": g["h"] if r["sd"] == "h" else g["a"],
                       "pos": r.get("pos"), "last_d": g["d"]}
        for code, own, opp, gf, ga in ((g["h"], h, a, g["hg"], g["ag"]),
                                       (g["a"], a, h, g["ag"], g["hg"])):
            row = _addo(tm.get(code, {}), {
                "n": 1, "seo": own["seo"], "sxo": own["sxo"],
                "seoL": own["seoL"], "sxoL": own["sxoL"],
                "geo": own["geo"], "gxo": own["gxo"],
                "gea": opp["geo"], "gxa": opp["gxo"], "gf": gf, "ga": ga,
            })
            row["last_pbp_d"] = g["d"]
            tm[code] = row
        lg = _addo(lg, {
            "n": 2, "seo": h["seo"] + a["seo"], "seoL": h["seoL"] + a["seoL"],
            "geo": h["geo"] + a["geo"], "gxo": h["gxo"] + a["gxo"],
            "teo": h["Teo"] + a["Teo"], "txo": h["Txo"] + a["Txo"],
            "tev": h["Tev"] + a["Tev"], "gf": g["hg"] + g["ag"],
        })

    xt, xl = {}, {}
    for b in BG:
        bx = b["B"]
        for code, own_sec, opp_sec, eng, enga, gf, ga in (
                (b["h"], bx["hp"], bx["ap"], bx["heng"], bx["aeng"], bx["hsg"], bx["asg"]),
                (b["a"], bx["ap"], bx["hp"], bx["aeng"], bx["heng"], bx["asg"], bx["hsg"])):
            row = _addo(xt.get(code, {}), {"nb": 1, "bsxo": own_sec, "bseo": opp_sec,
                                           "beng": eng, "benga": enga,
                                           "bgf": gf, "bga": ga})
            row["last_box_d"] = b["d"]
            xt[code] = row
        xl = _addo(xl, {"nb": 2, "bsec": bx["hp"] + bx["ap"],
                        "beng": bx["heng"] + bx["aeng"]})

    rows = [{
        "kind": "league", "schema": SCHEMA_STATE, "cutoff": cutoff,
        "last_pbp_d": G[-1]["d"] if G else None,
        "last_box_d": BG[-1]["d"] if BG else None,
        "n_pbp_games": len(G), "n_box_games": len(BG),
        "lg": lg, "lgb": xl, "const": dict(CONST),
    }]
    for code, value in tm.items():
        row = {"kind": "team", "team": code}
        row.update(value)
        row.update(xt.get(code, {}))
        rows.append(row)
    for pid, value in pl.items():
        row = {"kind": "player", "p": pid}
        row.update(value)
        row.update(meta[pid])
        rows.append(row)
    return rows


# --------------------------------------------------------------------------
# stage 3: shadow rows
# --------------------------------------------------------------------------

def ml2p(odds):
    """American moneyline text -> vig-inclusive implied probability."""
    if odds is None:
        return None
    text = str(odds)
    if text.upper() == "EVEN":
        return 0.5
    m = float(text[1:] if text.startswith("+") else text)
    if m < 0:
        return (0 - m) / ((0 - m) + 100)
    return 100 / (m + 100)


def tilt(pmf, factor):
    """p'(x) proportional to p(x) * factor**x."""
    w = [v * math.pow(factor, k) for k, v in enumerate(pmf)]
    z = sum(w)
    return [x / z for x in w]


def ge(pmf, k):
    """P(X >= k); 0 beyond the support."""
    return sum(pmf[k:]) if k < len(pmf) else 0


def pmf_mean(pmf):
    return sum(k * v for k, v in enumerate(pmf))


def band(q):
    if q >= 0.98:
        return "98+"
    if q >= 0.95:
        return "95-98"
    if q >= 0.90:
        return "90-95"
    return None


def bucket(value, cuts):
    """low < cuts[0] <= mid < cuts[1] <= high."""
    if value is None or cuts is None:
        return None
    if value < cuts[0]:
        return "low"
    if value < cuts[1]:
        return "mid"
    return "high"


def flip_rule(stat_total, stat_en_for, stat_6v5, k):
    """True when the threshold was reached only through pulled-goalie stats."""
    return stat_total >= k and (stat_total - stat_en_for - stat_6v5) < k


def status_of(g, opp, cutoff, slate, A, T, O):
    """Row status; the order of the tests is the precedence."""
    if g is None:
        return "NO_SCHEDULE"
    if opp is None:
        return "TEAM_MISMATCH"
    if cutoff > slate:
        return "LEAK_GUARD"
    if (A is None or A.get("tev") == 0 or A.get("ttoi") == 0
            or A.get("ev") == 0 or A.get("toi") == 0):
        return "NO_PLAYER_STATE"
    if A["n"] < 10 or T is None or O is None or T["n"] < 5 or O["n"] < 5:
        return "THIN_STATE"
    return "OK"


def compute_indices(A, T, O, L):
    """Share, context, exposure and tilt fields `f` for one skater.

    A / T / O / L are the player, team, opponent and league state rows.
    """
    c = L["const"]
    ls = L["lg"]["seo"] / L["lg"]["n"]
    lsb = L["lgb"]["bsec"] / L["lgb"]["nb"]

    def z(row, key):
        return _alt(row.get(key), 0)

    evsh = A["ev"] / A["tev"]
    toish = A["toi"] / A["ttoi"]
    reo = ((A["eo"] + 20 * evsh) / (A["teo"] + 20)) / evsh
    rxo = ((A["xo"] + 20 * evsh) / (A["txo"] + 20)) / evsh
    tseo = (T["seo"] + 10 * ls) / (T["n"] + 10)
    osxo = (O["sxo"] + 10 * ls) / (O["n"] + 10)
    tsxo = (T["sxo"] + 10 * ls) / (T["n"] + 10)
    oseo = (O["seo"] + 10 * ls) / (O["n"] + 10)
    ceo = tseo * osxo / (ls * ls)
    cxo = tsxo * oseo / (ls * ls)
    ceob = (((z(T, "bseo") + 10 * lsb) / (z(T, "nb") + 10))
            * ((z(O, "bsxo") + 10 * lsb) / (z(O, "nb") + 10)) / (lsb * lsb))
    cxob = (((z(T, "bsxo") + 10 * lsb) / (z(T, "nb") + 10))
            * ((z(O, "bseo") + 10 * lsb) / (z(O, "nb") + 10)) / (lsb * lsb))
    oshare = min(1, 5 * toish * reo)
    xshare = min(1, 6 * toish * rxo)
    f = {
        "evsh": evsh, "toish": toish, "reo": reo, "rxo": rxo,
        "ceo": ceo, "cxo": cxo, "ceo_box": ceob, "cxo_box": cxob,
        "xeo": reo * ceo, "xxo": rxo * cxo,
        "sdif": ((T["gf"] - T["ga"]) / (T["n"] + 10)) - ((O["gf"] - O["ga"]) / (O["n"] + 10)),
        "eos": oshare * A["tseo"] / A["n"],
        "xos": xshare * A["tsxo"] / A["n"],
        "on_ice_share_en_for": oshare, "on_ice_share_6v5": xshare,
        "Fp": 1 + c["kp_eo"] * reo * (ceo - 1) + c["kp_xo"] * rxo * (cxo - 1),
        "Fs": 1 + c["ks_eo"] * reo * (ceo - 1) + c["ks_xo"] * rxo * (cxo - 1),
    }
    toi_pg = A["toi"] / A["n"]
    f["ents"] = f["eos"] / toi_pg
    f["xnts"] = f["xos"] / toi_pg
    f["exp_team_sec_en_for"] = lsb * ceob
    f["exp_team_sec_6v5"] = lsb * cxob
    f["est_sec_en_for"] = f["on_ice_share_en_for"] * f["exp_team_sec_en_for"]
    f["est_sec_6v5"] = f["on_ice_share_6v5"] * f["exp_team_sec_6v5"]
    return f


def market_block(market, factor, kmax, stat):
    if (market is None or not isinstance(market.get("pmf"), list)
            or len(market["pmf"]) < 2):
        return None
    total = sum(market["pmf"])
    p = [v / total for v in market["pmf"]]
    pt = tilt(p, factor)
    rungs = []
    for k in range(1, kmax + 1):
        if not k < len(p):
            continue
        y, yt = ge(p, k), ge(pt, k)
        cls = "floor" if y >= 0.9 else ("ceiling" if y <= 0.1 else "mid")
        if cls == "floor":
            bd = band(y)
        elif cls == "ceiling":
            bd = band(1 - y)
        else:
            bd = None
        rungs.append({"k": k, "dabble_line": k - 0.5, "p_yes": y, "p_no": 1 - y,
                      "p_yes_tilt": yt, "move_pp": 100 * (yt - y),
                      "class": cls, "band": bd})
    return {"stat": stat, "F": factor, "mean_prod": pmf_mean(p),
            "mean_tilt": pmf_mean(pt),
            "features_asof": market.get("features_asof"), "rungs": rungs}


def _sort_key(value):
    return (0, "") if value is None else (1, value)


def stage3_shadow(values, now_utc=None):
    """Shadow rows from a mixed list of JSON values (mirror of stage3_shadow.jq).

    The list may hold, in any order: state rows (`kind`), one forecast file
    (`model_version`), schedule files (`gameWeek`), ESPN scoreboard files
    (`events`) and one cuts file (`cuts`).
    """
    L, T, P, F, S, E, C = None, {}, {}, None, [], [], None
    for x in values:
        if not isinstance(x, dict):
            continue
        if "kind" in x:
            if x["kind"] == "league":
                L = x
            elif x["kind"] == "team":
                T[x["team"]] = x
            else:
                P[x["p"]] = x
        elif "model_version" in x:
            F = x
        elif "gameWeek" in x:
            for week in x["gameWeek"]:
                for game in week.get("games", []):
                    S.append({"id": game.get("id"), "d": week.get("date"),
                              "st": game.get("startTimeUTC"),
                              "H": _dig(game, "homeTeam", "abbrev"),
                              "A": _dig(game, "awayTeam", "abbrev")})
        elif "events" in x:
            for event in x["events"]:
                comps = event.get("competitions") or []
                odds = (comps[0].get("odds") if comps and comps[0] else None) or []
                o = _alt(odds[0] if odds else None, None)
                E.append({
                    "st": event["date"][0:16],
                    "status": _dig(event, "status", "type", "name"),
                    "H": tc(_alt(_dig(o, "homeTeamOdds", "team", "abbreviation"), "")),
                    "A": tc(_alt(_dig(o, "awayTeamOdds", "team", "abbreviation"), "")),
                    "det": _alt(_dig(o, "details"), None),
                    "mlh": _alt(_dig(o, "moneyline", "home", "close", "odds"), None),
                    "mla": _alt(_dig(o, "moneyline", "away", "close", "odds"), None),
                    "ou": _alt(_dig(o, "overUnder"), None),
                })
        elif "cuts" in x:
            C = x

    slate = F["date"]
    ls = L["lg"]["seo"] / L["lg"]["n"]  # noqa: F841 (kept for parity with jq)
    lsb = L["lgb"]["bsec"] / L["lgb"]["nb"]
    SM = {}
    for game in sorted(S, key=lambda r: r["id"]):
        SM.setdefault(_jq_str(game["id"]), game)
    EM = {}
    for e in E:
        EM[e["H"] + "_" + e["A"] + "_" + e["st"]] = e
    gen = F["generated"][0:19] + "Z"
    nowz = now_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    cuts = (C or {}).get("cuts") or {}
    mlc = (C or {}).get("ml")

    rows = []
    for key, pl in F["players"].items():
        g = SM.get(_jq_str(pl.get("event_id")))
        tm = tc(_alt(pl.get("team"), ""))
        if g is None:
            opp = None
        elif tm == g["H"]:
            opp = g["A"]
        elif tm == g["A"]:
            opp = g["H"]
        else:
            opp = None
        A = P.get(_jq_str(pl.get("athlete_id")))
        Tm = T.get(tm)
        Op = None if opp is None else T.get(opp)
        status = status_of(g, opp, L["cutoff"], slate, A, Tm, Op)

        e = None
        if g is not None and opp is not None:
            e = EM.get(g["H"] + "_" + g["A"] + "_" + g["st"][0:16])
        ml = None
        if (e is not None and e["status"] == "STATUS_SCHEDULED"
                and e["mlh"] is not None and e["mla"] is not None):
            ih, ia = ml2p(e["mlh"]), ml2p(e["mla"])
            ph = ih / (ih + ia)
            ml = {"src": "espn_dk_two_sided", "home_win_prob": ph,
                  "team_win_prob": ph if tm == g["H"] else 1 - ph,
                  "details": e["det"], "total": e["ou"]}

        f = compute_indices(A, Tm, Op, L) if status == "OK" else None
        tmiss = None if Tm is None else _alt(Tm.get("nb"), 0) - _alt(Tm.get("n"), 0)
        omiss = None if Op is None else _alt(Op.get("nb"), 0) - _alt(Op.get("n"), 0)
        late = g is not None and gen >= g["st"]

        flags = []
        if status == "THIN_STATE":
            flags.append("EN_THIN_STATE")
        if status == "NO_PLAYER_STATE":
            flags.append("EN_NO_PLAYER_STATE")
        if _alt(tmiss, 0) > 0 or _alt(omiss, 0) > 0:
            flags.append("EN_STALE_STATE")
        if late:
            flags.append("EN_FORECAST_AFTER_START")
        if f is not None and f["rxo"] >= 1.5 and A["xo"] >= 8:
            flags.append("EN_6V5_ROLE")
        if f is not None and f["reo"] >= 1.5 and A["eo"] >= 5:
            flags.append("EN_FOR_ROLE")
        if ml is not None and ml["team_win_prob"] >= 0.65:
            flags.append("EN_HEAVY_FAV")
        if ml is not None and ml["team_win_prob"] <= 0.35:
            flags.append("EN_HEAVY_DOG")
        if ml is None:
            flags.append("EN_NO_PREGAME_LINE")

        ml_out = None
        if ml is not None:
            # The jq stage needs the cuts file here; without it the two
            # moneyline forecasts are left null instead of failing.
            ml_out = dict(ml)
            ml_out["exp_team_sec_en_for_ml"] = None if mlc is None else (
                lsb + mlc["sec_slope_per_prob"] * (ml["team_win_prob"] - 0.5))
            ml_out["exp_team_eng_for_ml"] = None if mlc is None else (
                mlc["eng_base"] + mlc["eng_slope_per_prob"] * (ml["team_win_prob"] - 0.5))

        markets = pl.get("markets") or {}
        rows.append({
            "schema": SCHEMA_SHADOW,
            "generated_at_utc": nowz,
            "forecast_generated_utc": gen,
            "slate_date": slate,
            "game_id": _jq_str(pl.get("event_id")),
            "start_utc": None if g is None else _alt(g["st"], None),
            "home": None if g is None else _alt(g["H"], None),
            "away": None if g is None else _alt(g["A"], None),
            "athlete_id": _jq_str(pl.get("athlete_id")),
            "player": pl.get("display"),
            "player_key": key,
            "team": tm,
            "opp": opp,
            "is_home": None if g is None else (tm == g["H"]),
            "pos": None if A is None else _alt(A.get("pos"), None),
            "status": status,
            "flags": flags,
            "state_cutoff": L["cutoff"],
            "state_last_pbp_d": L.get("last_pbp_d"),
            "state_last_box_d": L.get("last_box_d"),
            "team_games_missing_pbp": tmiss,
            "opp_games_missing_pbp": omiss,
            "n_prior_games": 0 if A is None else _alt(A.get("n"), 0),
            "inv": None if A is None else {
                "all": A.get("ev"), "en_for": A.get("eo"),
                "six_on_five": A.get("xo"), "pts": A.get("pts"),
                "pts_en_for": A.get("pe"), "pts_6v5": A.get("px")},
            "f": f,
            "buckets": None if f is None else {
                name: bucket(f[name], cuts.get(name))
                for name in ("xeo", "xxo", "reo", "rxo", "sdif", "Fp")},
            "ml": ml_out,
            "markets": {
                "points": market_block(markets.get("player_points"),
                                       1 if f is None else f["Fp"], 3, "points"),
                "shots_on_goal": market_block(markets.get("player_shots_on_goal"),
                                              1 if f is None else f["Fs"], 6,
                                              "shots_on_goal"),
            },
            "prot_required_on_yes": True,
            "applied": False,
            "weight": 0,
            "stake_usd_change": 0,
        })
    rows.sort(key=lambda r: (_sort_key(r["game_id"]), _sort_key(r["team"]),
                             _sort_key(r["player_key"])))
    return rows


# --------------------------------------------------------------------------
# stage 4: leg annotator and post-mortem flip tag
# --------------------------------------------------------------------------

def parse_ticker(ticker):
    parts = (ticker or "").split("-")
    series = parts[0] if parts and parts[0] else None
    threshold = int(parts[-1]) if len(parts) > 1 and parts[-1].isdigit() else None
    return {"series": series, "market": SERIES_MARKET.get(series),
            "threshold": threshold}


def shadow_join_key(slate_date, team, player):
    return (slate_date, tc(team) if team else team, norm_name(player))


def index_shadow(rows):
    """Lookup of shadow rows by (slate date, NHL team code, letters-only name)."""
    return {shadow_join_key(r["slate_date"], r["team"], r["player"]): r for r in rows}


def _leg_fields(leg):
    ticker = leg.get("ticker") or leg.get("k") or leg.get("m")
    parsed = parse_ticker(ticker)
    threshold = leg.get("threshold", leg.get("th"))
    if threshold is None:
        threshold = parsed["threshold"]
    side = (leg.get("side") or leg.get("sd") or "").lower() or None
    return {
        "slate_date": leg.get("slate_date") or leg.get("date") or leg.get("d"),
        "ticker": ticker,
        "market": leg.get("market") or parsed["market"],
        "side": side,
        "threshold": None if threshold is None else int(threshold),
        "player": leg.get("player") or leg.get("pl"),
        "team": tc(leg.get("team") or leg.get("tm")) if (leg.get("team") or leg.get("tm")) else None,
        "opp": tc(leg.get("opp")) if leg.get("opp") else None,
        "ask": leg.get("ask"),
        "bid": leg.get("bid"),
        "cal_p": leg.get("cal_p", leg.get("cp")),
    }


def annotate_leg(shadow_row, leg):
    """Attach the shadow fields to one priced leg (schema cla248.nhl10.leg.v1).

    Information only: action is always "none" and nothing is applied. The
    watch tag follows the brief literally (side "no" and threshold 3).
    """
    lf = _leg_fields(leg)
    ask, bid = lf["ask"], lf["bid"]
    mid = (ask + bid) / 2 if (ask is not None and bid is not None) else None
    side, k, market = lf["side"], lf["threshold"], lf["market"]

    p_prod = p_tilt = None
    if shadow_row is not None and market in ("points", "shots_on_goal") and k is not None:
        block = (shadow_row.get("markets") or {}).get(market)
        rung = next((r for r in (block or {}).get("rungs", []) if r["k"] == k), None)
        if rung is not None and side in ("yes", "no"):
            p_prod = rung["p_yes"] if side == "yes" else 1 - rung["p_yes"]
            p_tilt = rung["p_yes_tilt"] if side == "yes" else 1 - rung["p_yes_tilt"]

    flip_base = None
    if market == "points" and side == "no":
        flip_base = FLIP_BASE_NO_POINTS.get(k)
    elif market == "points" and side == "yes" and k == 1:
        flip_base = FLIP_BASE_YES_POINTS_1

    f = (shadow_row or {}).get("f")
    return {
        "schema": SCHEMA_LEG,
        "slate_date": lf["slate_date"],
        "ticker": lf["ticker"],
        "market": market,
        "side": side,
        "threshold": k,
        "player": lf["player"],
        "team": lf["team"],
        "opp": lf["opp"] or (shadow_row or {}).get("opp"),
        "athlete_id": (shadow_row or {}).get("athlete_id"),
        "game_id": (shadow_row or {}).get("game_id"),
        "join": "OK" if shadow_row is not None else "NO_SHADOW_ROW",
        "ask": ask,
        "bid": bid,
        "mid": mid,
        "cal_p": lf["cal_p"],
        "p_prod_side": p_prod,
        "p_tilt_side": p_tilt,
        "move_pp": None if p_prod is None else 100 * (p_tilt - p_prod),
        "status": (shadow_row or {}).get("status"),
        "flags": list((shadow_row or {}).get("flags") or []),
        "buckets": (shadow_row or {}).get("buckets"),
        "f": None if f is None else {name: f.get(name) for name in
                                     ("reo", "rxo", "ceo", "cxo", "xeo", "xxo", "sdif", "Fp")},
        "team_win_prob": _dig(shadow_row, "ml", "team_win_prob"),
        "flip_base_rate": flip_base,
        "watch": ["EN_NO3_WATCH"] if (side == "no" and k == 3) else [],
        "prot_required": side == "yes",
        "action": "none",
        "applied": False,
        "weight": 0,
        "stake_usd_change": 0,
    }


def annotate_legs(shadow_rows, legs):
    lookup = index_shadow(shadow_rows)
    out = []
    for leg in legs:
        lf = _leg_fields(leg)
        row = lookup.get(shadow_join_key(lf["slate_date"], lf["team"], lf["player"]))
        out.append(annotate_leg(row, leg))
    return out


_PBP_PARTS = {
    "points": (("g", "a"), ("g_eo", "a_eo"), ("g_xo", "a_xo")),
    "goals": (("g",), ("g_eo",), ("g_xo",)),
    "assists": (("a",), ("a_eo",), ("a_xo",)),
    "shots_on_goal": (("s",), ("s_eo",), ("s_xo",)),
}
_BOX_PARTS = {"points": ("g", "a"), "goals": ("g",), "assists": ("a",),
              "shots_on_goal": ("sog",)}


def _won(result):
    if result is None:
        return None
    if isinstance(result, bool):
        return result
    if isinstance(result, (int, float)):
        return result >= 1
    text = str(result).strip().lower()
    if text in ("1", "won", "win", "hit", "true", "w"):
        return True
    if text in ("0", "lost", "loss", "miss", "false", "l"):
        return False
    return None


def postmortem_leg(leg, pbp_game, box_row):
    """Post-mortem flip tag for one settled leg (schema cla248.nhl10.pm.v1).

    `leg` is an annotated leg (needs athlete_id, market, side, threshold, team)
    plus `result` (or `w`). `pbp_game` is a stage 1 row or None, `box_row` a
    stage 1b row or None.

    flip = stat_total >= k and stat_total - stat_en_for - stat_6v5 < k. For a
    NO leg that is a loss caused by the pulled-goalie state; for a YES leg it
    is a hit that needed it. Without play-by-play the parts are unknown:
    FLIP_IMPOSSIBLE_BOX when the team had zero box empty-net goals for and
    zero own-goalie-pulled box seconds, otherwise UNKNOWN_NO_PBP.

    Precedence follows stage4b_postmortem.jq: NO_BOX (no source at all), DNP
    (player in neither source), NO_FLIP when the stat is below the threshold,
    then the play-by-play rule, then the box rule. The ESPN fallback
    (stage1c_espn_goals.jq and stage4c_postmortem_espn.jq) is NOT ported.
    """
    lf = _leg_fields(leg)
    market, side, k = lf["market"], lf["side"], lf["threshold"]
    pid = leg.get("athlete_id")
    pid = None if pid is None else str(pid)
    team = lf["team"]

    sec_en_for = sec_6v5 = eng_for = None
    box_stat = None
    if box_row is not None:
        home = team == box_row.get("h")
        away = team == box_row.get("a")
        if home or away:
            bx = box_row["B"]
            sec_en_for = bx["ap"] if home else bx["hp"]
            sec_6v5 = bx["hp"] if home else bx["ap"]
            eng_for = bx["heng"] if home else bx["aeng"]
        if pid is not None and market in _BOX_PARTS:
            for s in list(box_row.get("hsk") or []) + list(box_row.get("ask") or []):
                if str(s["p"]) == pid:
                    box_stat = sum(_alt(s.get(key), 0) for key in _BOX_PARTS[market])
                    break

    stat_total = stat_en_for = stat_6v5 = None
    pbp_player = None
    if pbp_game is not None and pid is not None and market in _PBP_PARTS:
        pbp_player = next((r for r in pbp_game.get("P", []) if str(r["p"]) == pid), None)
    src = None
    if pbp_player is not None:
        tot, eo, xo = _PBP_PARTS[market]
        stat_total = sum(_alt(pbp_player.get(key), 0) for key in tot)
        stat_en_for = sum(_alt(pbp_player.get(key), 0) for key in eo)
        stat_6v5 = sum(_alt(pbp_player.get(key), 0) for key in xo)
        src = "pbp"
    elif box_stat is not None:
        stat_total = box_stat
        src = "box"

    # Same precedence as stage4b_postmortem.jq (the reference):
    # NO_BOX > DNP > NO_FLIP (stat below k) > play-by-play rule > box rule.
    if box_row is None and pbp_game is None:
        flip_status = "NO_BOX"
    elif stat_total is None:
        flip_status = "DNP"
    elif k is not None and stat_total < k:
        flip_status = "NO_FLIP"
    elif src == "pbp":
        flip = k is not None and flip_rule(stat_total, stat_en_for, stat_6v5, k)
        flip_status = "FLIP" if flip else "NO_FLIP"
    elif eng_for == 0 and sec_6v5 == 0:
        flip_status = "FLIP_IMPOSSIBLE_BOX"
    else:
        flip_status = "UNKNOWN_NO_PBP"

    result = leg.get("result", leg.get("w"))
    won = _won(result)
    recount_hit = None
    if stat_total is not None and k is not None and side in ("yes", "no"):
        recount_hit = (stat_total >= k) if side == "yes" else (stat_total < k)
    grade_agrees = None
    if won is not None and recount_hit is not None:
        grade_agrees = recount_hit == won

    return {
        "src": src,
        "lost_to_flip": flip_status == "FLIP" and side == "no",
        "saved_by_flip": flip_status == "FLIP" and side == "yes",
        "recount_hit": recount_hit,
        "ask": leg.get("ask"),
        "mid": leg.get("mid"),
        "buckets": leg.get("buckets"),
        "flags": leg.get("flags"),
        "team_win_prob": leg.get("team_win_prob"),
        "schema": SCHEMA_PM,
        "slate_date": lf["slate_date"],
        "ticker": lf["ticker"],
        "market": market,
        "side": side,
        "threshold": k,
        "player": lf["player"],
        "athlete_id": pid,
        "team": team,
        "game_id": leg.get("game_id"),
        "stat_total": stat_total,
        "stat_en_for": stat_en_for,
        "stat_6v5": stat_6v5,
        "flip_status": flip_status,
        "team_sec_en_for_box": sec_en_for,
        "team_sec_6v5_box": sec_6v5,
        "team_eng_for_box": eng_for,
        "result": result,
        "grade_agrees": grade_agrees,
        "applied": False,
        "weight": 0,
        "stake_usd_change": 0,
    }


def postmortem_legs(legs, games, boxes):
    games_by_id = {str(g["id"]): g for g in games}
    boxes_by_id = {str(b["id"]): b for b in boxes}
    out = []
    for leg in legs:
        gid = None if leg.get("game_id") is None else str(leg["game_id"])
        out.append(postmortem_leg(leg, games_by_id.get(gid), boxes_by_id.get(gid)))
    return out


# --------------------------------------------------------------------------
# command line
# --------------------------------------------------------------------------

def build_parser():
    parser = argparse.ArgumentParser(
        description="CLA-248 NHL-10 empty-net TOI share shadow prototype "
                    "(research only; writes only to --out).")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("stage1", help="play-by-play files -> state rows")
    p.add_argument("--pbp", nargs="+", required=True)
    p.add_argument("--out")

    p = sub.add_parser("stage1b", help="box score files -> box state rows")
    p.add_argument("--box", nargs="+", required=True)
    p.add_argument("--out")

    p = sub.add_parser("stage2", help="as-of state for a cutoff date")
    p.add_argument("--games", nargs="+", required=True)
    p.add_argument("--boxes", nargs="+", required=True)
    p.add_argument("--cutoff", required=True, help="YYYY-MM-DD; games before it count")
    p.add_argument("--out")

    p = sub.add_parser("stage3", help="shadow rows for one slate")
    p.add_argument("--state", required=True)
    p.add_argument("--cuts", required=True)
    p.add_argument("--forecast", required=True)
    p.add_argument("--schedule", nargs="+", required=True)
    p.add_argument("--espn", nargs="*", default=[])
    p.add_argument("--out")

    p = sub.add_parser("annotate", help="attach shadow fields to priced legs")
    p.add_argument("--shadow", nargs="+", required=True)
    p.add_argument("--legs", nargs="+", required=True)
    p.add_argument("--out")

    p = sub.add_parser("postmortem", help="flip tag for settled annotated legs")
    p.add_argument("--legs", nargs="+", required=True)
    p.add_argument("--games", nargs="*", default=[])
    p.add_argument("--boxes", nargs="*", default=[])
    p.add_argument("--out")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.cmd == "stage1":
        rows = [stage1_game(g) for g in read_many(args.pbp)]
    elif args.cmd == "stage1b":
        rows = [stage1b_box(g) for g in read_many(args.box)]
    elif args.cmd == "stage2":
        rows = stage2_asof(read_many(args.games), read_many(args.boxes), args.cutoff)
    elif args.cmd == "stage3":
        values = read_many([args.state, args.cuts, args.forecast]
                           + list(args.schedule) + list(args.espn))
        rows = stage3_shadow(values)
    elif args.cmd == "annotate":
        rows = annotate_legs(read_many(args.shadow), read_many(args.legs))
    else:
        rows = postmortem_legs(read_many(args.legs), read_many(args.games),
                               read_many(args.boxes))
    write_rows(rows, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
