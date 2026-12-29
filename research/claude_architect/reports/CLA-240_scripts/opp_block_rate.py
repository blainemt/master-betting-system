#!/usr/bin/env python3
"""CLA-240 prototype: NHL opponent shot-blocking rate (catalog item NHL-02).

Written 2026-12-27. NOT executed in the research runner: every python3 form
was refused there. The executed reference is the three inline jq stages saved
beside this file (stage_a_block_events.jq, stage_b_asof.jq,
stage_c_shadow.jq). This module is a line-for-line port of those programs and
must reproduce their outputs in tests/out_stage_*.jsonl. Run
`python3 opp_block_rate.py --selftest` and `python3 -m unittest
test_opp_block_rate` before trusting it.

Safety: stdlib only. Never opens SQLite (paths ending in .db, .sqlite, -wal or
-shm are refused). Reads only JSON / JSONL files named on the command line.
Writes only to stdout. Shadow output only: every row carries
action == "log_only".

Stages
  A  one play-by-play file -> one row of shot-attempt counts per shooting side
     (opponent blocks kept apart from teammate blocks) and per skater.
  B  stage A rows + box-only rows + targets -> team-date rows ("td"),
     defence-game rows ("def") and target rows ("pl"), using only games on
     strictly earlier dates.
  C  one "pl" row -> one shadow row, schema cla240.nhl02.v1.
"""

import argparse
import json
import math
import os
import sys

K_IDX = 600          # pseudo-attempts, frozen index (CLA-150 definition)
K_CAL = 1200         # pseudo-attempts, calibrated index (slope near 1 out of sample)
K_EV = 500           # even-strength index
K_D = 250            # defencemen shooting
K_F = 400            # forwards shooting
K_L10 = 300          # last ten games
K_SOG_GAMES = 10     # pseudo-games for the shots-allowed and attempts-allowed indices
MIN_OPP_GAMES = 10   # play-by-play games a defence needs before the index is used
LOW_CUT = 0.981      # block_label low_block below this (cut frozen before Dec 3)
HIGH_CUT = 1.027     # block_label high_block at or above this
LEAKY_SFA = 1.020    # S1: low block and shots-allowed index at or above this
PRIORS = {"F": (0.2205, 0.2690), "D": (0.365, 0.2261)}  # 2025-26 (blocked, missed) shares
LEAN_LO = 0.97
LEAN_HI = 1.03
OWN_K = 60           # pseudo-attempts for a skater's own blocked / missed share
SCHEMA = "cla240.nhl02.v1"

TEAM_MAP = {"LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL", "UTAH": "UTA"}
ATTEMPT_TYPES = ("shot-on-goal", "missed-shot", "blocked-shot", "goal")
STATUSES = ("OK", "OK_STALE", "THIN_OPP_SAMPLE", "NO_OPP_HISTORY")
FLAGS = ("LOW_BLOCK_OPP", "HIGH_BLOCK_OPP", "S1_LEAKY_LOW_BLOCK", "STALE_OPP_WINDOW",
         "THIN_OPP_SAMPLE", "NO_OPP_HISTORY", "NO_PLAYER_HISTORY", "POS_DEFAULTED",
         "TEAM_CHANGED", "STALE_PLAYER_WINDOW", "FORECAST_MISSING")
REQUIRED_KEYS = ("schema", "sport", "catalog_id", "slate_date", "game_id", "start_utc",
                 "player_id", "player", "team", "opp", "home_away", "pos", "pos_known",
                 "status", "action", "forecast_generated", "forecast_features_asof",
                 "opp_def", "player_profile", "sog_tilt", "sog_tilt_cal", "sog_tilt_pos",
                 "sog", "flags", "consumers")
FORWARD_DATES = ("2026-12-26",)   # the jq target builder marks this slate lt = 1


# ---------------------------------------------------------------- jq helpers

def alt(*vals):
    """jq `a // b // c`: the first value that is neither null nor false."""
    for v in vals[:-1]:
        if v is not None and v is not False:
            return v
    return vals[-1]


def tostr(v):
    """jq `tostring` for the ids used here (strings pass through unchanged)."""
    if isinstance(v, str):
        return v
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def jq_add(xs):
    """jq `add`: left-to-right sum, None for an empty list."""
    tot = None
    for v in xs:
        tot = v if tot is None else tot + v
    return tot


def jq_round(x):
    """C round(): halves go away from zero (Python round() is banker rounding)."""
    f = math.floor(x)
    diff = x - f
    if x >= 0:
        return float(f + 1) if diff >= 0.5 else float(f)
    return float(f) if diff <= 0.5 else float(f + 1)


def r4(x):
    if x is None:
        return None
    return jq_round(x * 10000) / 10000


def tilt(p, factor):
    """p'(x) = p(x) * factor**x / Z."""
    w = [p[x] * math.pow(factor, x) for x in range(len(p))]
    z = jq_add(w)
    return [v / z for v in w]


def ge(p, k):
    """P(X >= k) from a pmf list."""
    return alt(jq_add(p[k:]), 0)


def pmf_mean(p):
    return jq_add([x * p[x] for x in range(len(p))])


# ------------------------------------------------------------------- stage A

def strength(side, code):
    """Strength for the shooting side. situationCode digits are
    [away goalie, away skaters, home skaters, home goalie]."""
    if side == "h":
        own_g, own_s, opp_g, opp_s = code[3:4], int(code[2:3]), code[0:1], int(code[1:2])
    else:
        own_g, own_s, opp_g, opp_s = code[0:1], int(code[1:2]), code[3:4], int(code[2:3])
    if opp_g == "0" or own_g == "0":
        return "ot"          # either net empty
    if own_s > opp_s:
        return "pp"
    if own_s < opp_s:
        return "sh"
    return "ev"


def _inc(d, key):
    d[key] = d.get(key, 0) + 1


def stage_a(pbp):
    """One NHL play-by-play document -> one stage A row."""
    home = pbp.get("homeTeam") or {}
    away = pbp.get("awayTeam") or {}
    hid, hab, aab = home.get("id"), home.get("abbrev"), away.get("abbrev")
    roster = {}
    for r in pbp.get("rosterSpots") or []:
        code = r.get("positionCode")
        pos = "D" if code == "D" else ("G" if code == "G" else "F")
        first = alt((r.get("firstName") or {}).get("default"), "")
        last = alt((r.get("lastName") or {}).get("default"), "")
        roster[tostr(r.get("playerId"))] = {
            "t": "h" if r.get("teamId") == hid else "a", "pos": pos, "nm": first + " " + last}

    score = {"h": 0, "a": 0}
    unk = 0
    team = {"h": {}, "a": {}}
    players = {}
    for e in pbp.get("plays") or []:
        period = e.get("periodDescriptor") or {}
        if period.get("periodType") == "SO":
            continue                                    # shootouts are dropped
        kind = e.get("typeDescKey")
        if kind not in ATTEMPT_TYPES:
            continue
        det = alt(e.get("details"), {})
        pid = tostr(alt(det.get("shootingPlayerId"), det.get("scoringPlayerId"), 0))
        r = roster.get(pid)
        if r is None:
            unk += 1
            continue
        sd = r["t"]                                     # shooting side from the roster
        s = strength(sd, alt(e.get("situationCode"), "1551"))
        if kind == "blocked-shot":
            ty = "tb" if alt(det.get("reason"), "blocked") == "teammate-blocked" else "b"
        elif kind == "missed-shot":
            ty = "m"
        else:
            ty = "s"
        diff = score["h"] - score["a"] if sd == "h" else score["a"] - score["h"]
        state = "L" if diff > 0 else ("R" if diff < 0 else "T")
        _inc(team[sd], s + "_" + ty)
        _inc(team[sd], r["pos"] + "_" + ty)
        if s == "ev":
            _inc(team[sd], "ev" + state + "_" + ty)
        number = period.get("number")
        if number is None or number <= 2:               # jq: null <= 2 is true
            _inc(team[sd], "p12_" + ty)
        _inc(players.setdefault(pid, {}), ty)
        if ty == "b" and det.get("blockingPlayerId") is not None:
            blocker = tostr(det.get("blockingPlayerId"))
            if roster.get(blocker) is not None:
                _inc(players.setdefault(blocker, {}), "bm")
        if kind == "goal":
            score[sd] += 1

    rows = []
    for pid, r in roster.items():                       # roster order, as jq to_entries
        c = players.get(pid)
        if r["pos"] == "G" and c is None:
            continue
        c = c or {}
        rows.append({"id": pid, "nm": r["nm"], "t": hab if r["t"] == "h" else aab,
                     "pos": r["pos"], "s": c.get("s", 0), "m": c.get("m", 0),
                     "b": c.get("b", 0), "tb": c.get("tb", 0), "bm": c.get("bm", 0)})
    return {"ga": 1, "g": tostr(pbp.get("id")), "d": pbp.get("gameDate"),
            "start": pbp.get("startTimeUTC"), "h": hab, "a": aab,
            "hg": home.get("score"), "ag": away.get("score"), "unk": unk,
            "H": team["h"], "A": team["a"], "P": rows}


def box_lite(box):
    """One NHL box score -> a box-only row, or None if the game is not final."""
    if box.get("gameState") not in ("OFF", "FINAL"):
        return None
    home = box.get("homeTeam") or {}
    away = box.get("awayTeam") or {}
    stats = box.get("playerByGameStats") or {}

    def team_rows(side, ab):
        side = side or {}
        out = []
        for p in list(side.get("forwards") or []) + list(side.get("defense") or []):
            out.append({"id": tostr(p.get("playerId")),
                        "bn": (p.get("name") or {}).get("default"), "t": ab,
                        "pos": "D" if p.get("position") == "D" else "F",
                        "sog": alt(p.get("sog"), 0), "pts": alt(p.get("points"), 0),
                        "gl": alt(p.get("goals"), 0), "as": alt(p.get("assists"), 0),
                        "blk": alt(p.get("blockedShots"), 0), "toi": p.get("toi")})
        return out

    return {"gb": 1, "g": tostr(box.get("id")), "d": box.get("gameDate"),
            "start": box.get("startTimeUTC"), "h": home.get("abbrev"), "a": away.get("abbrev"),
            "hg": home.get("score"), "ag": away.get("score"),
            "hsog": home.get("sog"), "asog": away.get("sog"),
            "P": team_rows(stats.get("homeTeam"), home.get("abbrev"))
            + team_rows(stats.get("awayTeam"), away.get("abbrev"))}


def build_targets(schedule, predictions, forward_dates=FORWARD_DATES):
    """Schedule week + production forecast file -> one target per forecast player."""
    events = {}
    for day in schedule.get("gameWeek") or []:
        for gm in day.get("games") or []:
            events[tostr(gm.get("id"))] = {
                "d": day.get("date"), "start": gm.get("startTimeUTC"),
                "h": (gm.get("homeTeam") or {}).get("abbrev"),
                "a": (gm.get("awayTeam") or {}).get("abbrev")}
    out = []
    for p in (predictions.get("players") or {}).values():
        e = events.get(tostr(p.get("event_id")))
        if e is None:
            continue
        t = alt(TEAM_MAP.get(p.get("team")), p.get("team"))
        markets = p.get("markets") or {}
        sg = markets.get("player_shots_on_goal") or {}
        pt = markets.get("player_points") or {}
        out.append({
            "tg": 1, "lt": 1 if e["d"] in forward_dates else 0, "d": e["d"],
            "g": tostr(p.get("event_id")), "id": tostr(p.get("athlete_id")),
            "nm": p.get("display"), "t": t,
            "opp": e["a"] if e["h"] == t else e["h"],
            "ha": "home" if e["h"] == t else ("away" if e["a"] == t else None),
            "start": e["start"], "pgen": predictions.get("generated"),
            "fa": alt(sg.get("features_asof"), None), "sm": alt(sg.get("mean"), None),
            "sp": alt(sg.get("pmf"), None), "pp": alt(pt.get("pmf"), None)})
    return out


# ------------------------------------------------------------------- stage B

def _g(o, key):
    return alt((o or {}).get(key), 0)


def side(o):
    """Collapse one shooting side's keyed counts (stage A `H` or `A`)."""
    def total(ty):
        return _g(o, "ev_" + ty) + _g(o, "pp_" + ty) + _g(o, "sh_" + ty) + _g(o, "ot_" + ty)

    def group(prefix):
        return (_g(o, prefix + "_s") + _g(o, prefix + "_m")
                + _g(o, prefix + "_b") + _g(o, prefix + "_tb"))

    x = {"s": total("s"), "m": total("m"), "b": total("b"), "tb": total("tb"),
         "ev_att": group("ev"), "ev_b": _g(o, "ev_b"),
         "D_att": group("D"), "D_b": _g(o, "D_b"),
         "F_att": group("F"), "F_b": _g(o, "F_b")}
    x["att"] = x["s"] + x["m"] + x["b"] + x["tb"]
    return x


def _zero():
    return {"n": 0, "af": 0, "bk": 0, "tbk": 0, "sf": 0, "mf": 0, "afe": 0, "bke": 0,
            "afD": 0, "bkD": 0, "afF": 0, "bkF": 0, "L": [], "nb": 0, "sfb": 0, "bkb": 0,
            "last": None}


def _upd(T, x, d):
    """Add one play-by-play game to a defence (x = the opposing shooters' counts)."""
    T["n"] += 1
    T["af"] += x["att"]
    T["bk"] += x["b"]            # opponent blocks only
    T["tbk"] += x["tb"]
    T["sf"] += x["s"]
    T["mf"] += x["m"]
    T["afe"] += x["ev_att"]
    T["bke"] += x["ev_b"]
    T["afD"] += x["D_att"]
    T["bkD"] += x["D_b"]
    T["afF"] += x["F_att"]
    T["bkF"] += x["F_b"]
    T["L"] = (T["L"] + [[x["att"], x["b"], x["s"]]])[-10:]
    T["last"] = d


def _updb(T, sog_faced, blocks_made, d):
    """Add one box-only game: shots on goal faced and blocks made, nothing else."""
    T["nb"] += 1
    T["sfb"] += sog_faced
    T["bkb"] += blocks_made
    T["last"] = d


def _sh(x, n, k, p):
    return (x + k * p) / (n + k)


def feat(T, L):
    """As-of features of defence T given league sums L (both strictly prior-date)."""
    if T is None or L["af"] == 0 or L["afD"] == 0 or L["afF"] == 0 or L["afe"] == 0:
        return None
    bl = L["bk"] / L["af"]
    ble = L["bke"] / L["afe"]
    bl_d = L["bkD"] / L["afD"]
    bl_f = L["bkF"] / L["afF"]
    sl = (L["sf"] + L["sfb"]) / (L["n"] + L["nb"])
    al = L["af"] / L["n"]
    la = alt(jq_add([g[0] for g in T["L"]]), 0)
    lb = alt(jq_add([g[1] for g in T["L"]]), 0)
    return {
        "n": T["n"], "nb": T["nb"], "af": T["af"], "bk": T["bk"], "tbk": T["tbk"],
        "sf": T["sf"], "afD": T["afD"], "bkD": T["bkD"], "afF": T["afF"], "bkF": T["bkF"],
        "last": T["last"], "lg_share": bl, "lg_share_D": bl_d, "lg_share_F": bl_f,
        "idx": _sh(T["bk"], T["af"], K_IDX, bl) / bl,
        "idx_cal": _sh(T["bk"], T["af"], K_CAL, bl) / bl,
        "idx_ev": _sh(T["bke"], T["afe"], K_EV, ble) / ble,
        "idx_D": _sh(T["bkD"], T["afD"], K_D, bl_d) / bl_d,
        "idx_F": _sh(T["bkF"], T["afF"], K_F, bl_f) / bl_f,
        "idx_l10": _sh(lb, la, K_L10, bl) / bl,
        "sfa": ((T["sf"] + T["sfb"] + K_SOG_GAMES * sl) / (T["n"] + T["nb"] + K_SOG_GAMES)) / sl,
        "afa": ((T["af"] + K_SOG_GAMES * al) / (T["n"] + K_SOG_GAMES)) / al,
        "bkb": T["bkb"], "sfb": T["sfb"]}


def _by_date(rows):
    out = {}
    for r in rows:
        out.setdefault(r.get("d"), []).append(r)        # stable, like jq group_by
    return out


def stage_b(rows):
    """Chronological pass. Everything emitted for a date uses state built from
    strictly earlier dates; that date's games enter the state afterwards."""
    games = [r for r in rows if r.get("ga") == 1]
    have = set(r.get("g") for r in games)
    boxes = [r for r in rows if r.get("gb") == 1 and r.get("g") not in have]
    targets = [r for r in rows if r.get("tg") == 1]
    dates = sorted(set(r.get("d") for r in games + boxes + targets),
                   key=lambda v: (v is not None, v or ""))
    g_by, b_by, t_by = _by_date(games), _by_date(boxes), _by_date(targets)
    tm, lg, pl, out = {}, _zero(), {}, []
    for d in dates:
        for t, state in tm.items():                     # first-seen team order
            out.append({"k": "td", "d": d, "t": t, "f": feat(state, lg)})
        for gm in g_by.get(d, []):
            pairs = ((gm.get("a"), gm.get("h"), "home", gm.get("H")),
                     (gm.get("h"), gm.get("a"), "away", gm.get("A")))
            for defence, shooters, ha, counts in pairs:
                r = side(counts)
                out.append({"k": "def", "g": gm.get("g"), "d": d, "def": defence,
                            "sh": shooters, "sh_ha": ha, "f": feat(tm.get(defence), lg),
                            "r": dict((k, r[k]) for k in ("att", "b", "tb", "s", "m", "D_att",
                                                          "D_b", "F_att", "F_b"))})
        for t in t_by.get(d, []):
            own = pl.get(t.get("id"))
            row = dict(t)
            row.update({"k": "pl", "own": dict(own) if own is not None else None,
                        "of": feat(tm.get(t.get("opp")), lg)})
            out.append(row)
        for gm in g_by.get(d, []):
            xh, xa = side(gm.get("H")), side(gm.get("A"))
            _upd(tm.setdefault(gm.get("h"), _zero()), xa, d)   # home defence faces away shooters
            _upd(tm.setdefault(gm.get("a"), _zero()), xh, d)
            _upd(lg, xh, d)
            _upd(lg, xa, d)
            for q in gm.get("P") or []:
                w = pl.setdefault(q["id"], {"gp": 0, "s": 0, "m": 0, "b": 0, "tb": 0,
                                            "bm": 0, "gpb": 0})
                w["gp"] += 1
                for key in ("s", "m", "b", "tb", "bm"):
                    w[key] += q[key]
                w["t"], w["pos"], w["last"] = q.get("t"), q.get("pos"), d
        for gm in b_by.get(d, []):
            plist = gm.get("P") or []
            hb = alt(jq_add([q.get("blk") for q in plist if q.get("t") == gm.get("h")]), 0)
            ab = alt(jq_add([q.get("blk") for q in plist if q.get("t") == gm.get("a")]), 0)
            _updb(tm.setdefault(gm.get("h"), _zero()), gm["asog"], hb, d)
            _updb(tm.setdefault(gm.get("a"), _zero()), gm["hsog"], ab, d)
            lg["nb"] += 2
            lg["sfb"] += gm["hsog"] + gm["asog"]
            lg["bkb"] += hb + ab
            for q in plist:
                w = pl.setdefault(q["id"], {"gp": 0, "s": 0, "m": 0, "b": 0, "tb": 0,
                                            "bm": 0, "gpb": 0, "pos": q.get("pos")})
                w["gpb"] += 1
                w["t"], w["last"] = q.get("t"), d
    return out


# ------------------------------------------------------------------- stage C

def stage_c(row):
    """One stage B "pl" row -> one shadow row (None for any other row)."""
    if row.get("k") != "pl":
        return None
    r, o, w = row, row.get("of"), row.get("own")
    pos_known = w is not None and w.get("pos") is not None and w.get("pos") != "G"
    pos = w["pos"] if pos_known else "F"
    pb, pm = PRIORS["D"] if pos == "D" else PRIORS["F"]
    if o is None:
        status = "NO_OPP_HISTORY"
    elif o["n"] < MIN_OPP_GAMES:
        status = "THIN_OPP_SAMPLE"
    elif o["nb"] > 0:
        status = "OK_STALE"
    else:
        status = "OK"
    ok = status in ("OK", "OK_STALE")

    def factor(index):
        return (1 - pb * index - pm) / (1 - pb - pm)

    idx_pos = None if o is None else (o["idx_D"] if pos == "D" else o["idx_F"])
    f6 = factor(o["idx"]) if ok else None
    f12 = factor(o["idx_cal"]) if ok else None
    fpos = factor(idx_pos) if ok else None
    if ok:
        label = "low_block" if o["idx"] < LOW_CUT else ("high_block" if o["idx"] >= HIGH_CUT else "mid")
        s1 = bool(o["idx"] < LOW_CUT and o["sfa"] >= LEAKY_SFA)
    else:
        label, s1 = None, False
    att = 0 if w is None else w["s"] + w["m"] + w["b"] + w["tb"]
    sp = r.get("sp")
    tp = tilt(sp, f6) if (sp is not None and f6 is not None) else None
    tc = tilt(sp, f12) if (sp is not None and f12 is not None) else None

    opp_def = None
    if o is not None:
        opp_def = {
            "games_pbp": o["n"], "games_box_only": o["nb"], "last_game": o["last"],
            "att_faced": o["af"], "blocks": o["bk"], "teammate_blocks_excluded": o["tbk"],
            "league_block_share": r4(o["lg_share"]), "opp_block_idx": r4(o["idx"]),
            "opp_block_idx_cal": r4(o["idx_cal"]), "opp_block_idx_ev": r4(o["idx_ev"]),
            "opp_block_idx_pos": r4(idx_pos), "opp_block_idx_l10": r4(o["idx_l10"]),
            "opp_sog_allowed_idx": r4(o["sfa"]), "opp_att_allowed_idx": r4(o["afa"]),
            "block_label": label, "leaky_low_block": s1}
    profile = None
    if w is not None:
        gp = w["gp"]
        profile = {
            "games": gp, "games_box_only": w["gpb"], "last_game": w.get("last"),
            "att_pg": r4(att / gp) if gp > 0 else None,
            "sog_pg": r4(w["s"] / gp) if gp > 0 else None,
            "own_block_share": r4((w["b"] + OWN_K * pb) / (att + OWN_K)),
            "own_miss_share": r4((w["m"] + OWN_K * pm) / (att + OWN_K)),
            "blocks_made_pg": r4(w["bm"] / gp) if gp > 0 else None}
    sog = None
    if sp is not None:
        sog = {"mean_prod": r4(pmf_mean(sp)),
               "mean_tilt": None if tp is None else r4(pmf_mean(tp)),
               "mean_tilt_cal": None if tc is None else r4(pmf_mean(tc)),
               "rungs": [{"k": k, "p_prod": r4(ge(sp, k)),
                          "p_tilt": None if tp is None else r4(ge(tp, k)),
                          "p_tilt_cal": None if tc is None else r4(ge(tc, k))}
                         for k in range(1, 7)]}
    flags = []
    if label == "low_block":
        flags.append("LOW_BLOCK_OPP")
    if label == "high_block":
        flags.append("HIGH_BLOCK_OPP")
    if s1:
        flags.append("S1_LEAKY_LOW_BLOCK")
    if o is not None and o["nb"] > 0:
        flags.append("STALE_OPP_WINDOW")
    if status == "THIN_OPP_SAMPLE":
        flags.append("THIN_OPP_SAMPLE")
    if o is None:
        flags.append("NO_OPP_HISTORY")
    if w is None:
        flags.append("NO_PLAYER_HISTORY")
    if not pos_known:
        flags.append("POS_DEFAULTED")
    if w is not None and w.get("t") != r.get("t"):
        flags.append("TEAM_CHANGED")
    if w is not None and w["gpb"] > 0:
        flags.append("STALE_PLAYER_WINDOW")
    if sp is None:
        flags.append("FORECAST_MISSING")
    if f12 is None:
        lean = None
    elif f12 <= LEAN_LO:
        lean = "less"
    elif f12 >= LEAN_HI:
        lean = "more"
    else:
        lean = "none"
    return {
        "schema": SCHEMA, "sport": "NHL", "catalog_id": "NHL-02",
        "slate_date": r.get("d"), "game_id": r.get("g"), "start_utc": r.get("start"),
        "player_id": r.get("id"), "player": r.get("nm"), "team": r.get("t"),
        "opp": r.get("opp"), "home_away": r.get("ha"), "pos": pos, "pos_known": pos_known,
        "status": status, "action": "log_only",
        "forecast_generated": alt(r.get("pgen"), None),
        "forecast_features_asof": alt(r.get("fa"), None),
        "opp_def": opp_def, "player_profile": profile,
        "sog_tilt": r4(f6), "sog_tilt_cal": r4(f12), "sog_tilt_pos": r4(fpos),
        "sog": sog, "flags": flags,
        "consumers": {
            "parlay_builder": {"use": "log_only", "applies_to": "KXNHLPTS NO at ask 0.90+",
                               "s1_watch": s1, "prot_yes_effect": "none",
                               "if_promoted": "switch_to_player_in_other_game"},
            "dabble16": {"use": "log_only", "sog_lean": lean,
                         "sog_2plus_shift": None if tc is None else r4(ge(tc, 2) - ge(sp, 2))},
            "prebet_audit": {"block_label": label, "leaky_low_block": s1,
                             "opp_block_idx": None if o is None else r4(o["idx"]),
                             "opp_sog_allowed_idx": None if o is None else r4(o["sfa"]),
                             "sog_tilt_cal": r4(f12)}}}


def validate_shadow_row(row):
    """Return a list of schema problems (empty when the row is valid)."""
    problems = ["missing key: " + k for k in REQUIRED_KEYS if k not in row]
    if problems:
        return problems
    if row["schema"] != SCHEMA:
        problems.append("schema is not " + SCHEMA)
    if row["status"] not in STATUSES:
        problems.append("unknown status: %r" % (row["status"],))
    if row["action"] != "log_only":
        problems.append("action must be log_only")
    flags = row["flags"]
    if not isinstance(flags, list) or any(f not in FLAGS for f in flags):
        problems.append("flags must be a list drawn from the eleven known names")
        flags = []
    ok = row["status"] in ("OK", "OK_STALE")
    for key in ("sog_tilt", "sog_tilt_cal", "sog_tilt_pos"):
        if ok and row[key] is None:
            problems.append(key + " is null although status is " + row["status"])
        if not ok and row[key] is not None:
            problems.append(key + " must be null when status is " + str(row["status"]))
    if (row["opp_def"] is None) != (row["status"] == "NO_OPP_HISTORY"):
        problems.append("opp_def must be null exactly when status is NO_OPP_HISTORY")
    if (row["sog"] is None) != ("FORECAST_MISSING" in flags):
        problems.append("FORECAST_MISSING must be set exactly when sog is null")
    shares = []
    if row["opp_def"] is not None:
        shares.append(("opp_def.league_block_share", row["opp_def"].get("league_block_share")))
    if row["player_profile"] is not None:
        shares.append(("player_profile.own_block_share", row["player_profile"].get("own_block_share")))
        shares.append(("player_profile.own_miss_share", row["player_profile"].get("own_miss_share")))
    for name, v in shares:
        if v is None or not 0 <= v <= 1:
            problems.append(name + " outside [0, 1]")
    if row["sog"] is not None:
        rungs = row["sog"].get("rungs") or []
        if [rg.get("k") for rg in rungs] != [1, 2, 3, 4, 5, 6]:
            problems.append("sog.rungs must cover k = 1..6 in order")
        for name in ("p_prod", "p_tilt", "p_tilt_cal"):
            prev = None
            for rg in rungs:
                v = rg.get(name)
                if v is None:
                    if name == "p_prod" or ok:
                        problems.append("sog.rungs %s missing at k=%s" % (name, rg.get("k")))
                    continue
                if name != "p_prod" and not ok:
                    problems.append("sog.rungs %s must be null when status is not OK" % name)
                if not 0 <= v <= 1:
                    problems.append("sog.rungs %s outside [0, 1] at k=%s" % (name, rg.get("k")))
                if prev is not None and v > prev + 1e-12:
                    problems.append("sog.rungs %s increases at k=%s" % (name, rg.get("k")))
                prev = v
    cons = row["consumers"]
    if not isinstance(cons, dict) or sorted(cons) != ["dabble16", "parlay_builder", "prebet_audit"]:
        problems.append("consumers must hold parlay_builder, dabble16 and prebet_audit")
    else:
        for name in ("parlay_builder", "dabble16"):
            if cons[name].get("use") != "log_only":
                problems.append("consumers.%s.use must be log_only" % name)
    return problems


# ----------------------------------------------------------- files, CLI, tests

def read_rows(path):
    """Read a JSON document (returned as a one-item list) or a JSONL file."""
    low = path.lower()
    if low.endswith((".db", ".sqlite", ".sqlite3", "-wal", "-shm")):
        raise ValueError("refusing to open a database file: " + path)
    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read()
    try:
        doc = json.loads(text)
    except ValueError:
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    return doc if isinstance(doc, list) else [doc]


def json_diff(a, b, tol=1e-9, path="$"):
    """Differences between two parsed JSON values; numbers within tol, key order ignored."""
    if isinstance(a, bool) or isinstance(b, bool):
        return [] if (type(a) is type(b) and a == b) else ["%s: %r != %r" % (path, a, b)]
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return [] if abs(a - b) <= tol else ["%s: %r != %r" % (path, a, b)]
    if isinstance(a, dict) and isinstance(b, dict):
        out = ["%s: key sets differ on %s" % (path, k) for k in sorted(set(a) ^ set(b))]
        for k in sorted(set(a) & set(b)):
            out += json_diff(a[k], b[k], tol, path + "." + k)
        return out
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return ["%s: length %d != %d" % (path, len(a), len(b))]
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out += json_diff(x, y, tol, "%s[%d]" % (path, i))
        return out
    return [] if a == b else ["%s: %r != %r" % (path, a, b)]


def selftest():
    """Run the three stages on the fixtures and compare with the jq outputs."""
    tests = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests")

    def rows(name):
        return read_rows(os.path.join(tests, name))

    a = [stage_a(rows("fixture_pbp.json")[0])]
    b = stage_b(rows("fixture_stage_a_rows.jsonl") + rows("fixture_targets.jsonl"))
    c = [x for x in (stage_c(rw) for rw in b) if x is not None]
    c_from_gold = [x for x in (stage_c(rw) for rw in rows("out_stage_b.jsonl")) if x is not None]
    checks = [
        ("stage A equals tests/out_stage_a.jsonl", json_diff(a, rows("out_stage_a.jsonl"))),
        ("stage B equals tests/out_stage_b.jsonl", json_diff(b, rows("out_stage_b.jsonl"))),
        ("stage C equals tests/out_stage_c.jsonl", json_diff(c, rows("out_stage_c.jsonl"))),
        ("stage C on the jq stage B rows", json_diff(c_from_gold, rows("out_stage_c.jsonl"))),
        ("every shadow row validates", [p for row in c for p in validate_shadow_row(row)]),
    ]
    failed = 0
    for name, problems in checks:
        print(("PASS  " if not problems else "FAIL  ") + name)
        for p in problems[:10]:
            print("      " + p)
        failed += 1 if problems else 0
    print("%d of %d checks passed" % (len(checks) - failed, len(checks)))
    return 1 if failed else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-240 opponent shot-blocking shadow prototype")
    ap.add_argument("--stage", choices=("a", "b", "c"))
    ap.add_argument("--slate-date", help="stage c only: keep rows for this slate date")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("files", nargs="*")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.stage:
        ap.error("give --stage a|b|c or --selftest")
    rows = []
    for path in args.files:
        rows += read_rows(path)
    if args.stage == "a":
        out = [stage_a(doc) for doc in rows]
    elif args.stage == "b":
        out = stage_b(rows)
    else:
        out = [x for x in (stage_c(rw) for rw in rows) if x is not None]
        if args.slate_date:
            out = [x for x in out if x["slate_date"] == args.slate_date]
    for row in out:
        sys.stdout.write(json.dumps(row, separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
