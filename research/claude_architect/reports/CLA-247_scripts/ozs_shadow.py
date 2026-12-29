#!/usr/bin/env python3
"""CLA-247 / catalog NHL-09: offensive-zone start shadow feed (Python port).

Port of the four jq stage programs beside this file:

    stage1_faceoffs.jq    play-by-play           -> one game row (faceoff zones, twin counts)
    stage2_state.jq       game rows + priors     -> as-of state (league, skater, team rows)
    stage3_shadow.jq      state + forecast       -> shadow rows   (schema cla247.nhl09.v1)
    stage4_postmortem.jq  shadow + box scores    -> graded rows   (schema cla247.nhl09.pm.v1)
    stage5_leg_annotate.jq shadow + leg rows     -> annotated legs (schema cla247.nhl09.leg.v1)

STATUS: NOT EXECUTED. Every python3 form is refused in the research runner, so
this file has never been run. The jq programs are the reference; run
`python3 -m unittest test_ozs_shadow -v` in this folder before any other use.

Shadow only. Files in, JSONL out. No SQLite, no network, no production import.
Nothing here places, sizes, vetoes or re-prices a leg: every shadow row carries
prob_delta 0, action "none" and shadow_only true.

Parity notes (jq semantics mirrored on purpose):
  * rounding is floor(x * 1e4 + 0.5) / 1e4 and floor(x * 1e6 + 0.5) / 1e6;
  * the tercile is taken on the unrounded index;
  * `a // b` in jq falls through on null AND false (see alt());
  * probability tails are summed left to right with a plain loop (the builtin
    sum() is compensated from Python 3.12 and could differ in the last bit);
  * `if $pmf then` in jq is true for an empty list, so an empty pmf gives rungs of 0.
"""

import argparse
import json
import math
import sys
from datetime import datetime, timezone

GAME_SCHEMA = "cla247.nhl09.game.v1"
STATE_SCHEMA = "cla247.nhl09.state.v1"
SHADOW_SCHEMA = "cla247.nhl09.v1"
PM_SCHEMA = "cla247.nhl09.pm.v1"

K_SHRINK = 30
WINDOW_S = 40
PRIOR_MIN = 40
CUTS = [-0.033, 0.057]
TEAM_EDGE_CUTS = [-0.046, 0.017]
MIN_TEAM_GAMES = 5
THIN_N = 30
SOG_FLOOR_REL_CUT = 0.052
LEG_SCHEMA = "cla247.nhl09.leg.v1"

TEAM_MAP = {"LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL", "UTAH": "UTA"}

_ASCII_LOWER = {c: c + 32 for c in range(65, 91)}
_FOLD = (
    ("áàâäãåÁÄÅ", "a"), ("éèêëěÉ", "e"), ("íìîïÍ", "i"), ("óòôöõøÓÖØ", "o"), ("úùûüůÚÜ", "u"),
    ("ýÿÝ", "y"), ("čćçČĆ", "c"), ("šŠ", "s"), ("žŽ", "z"), ("řŘ", "r"), ("ňñ", "n"),
    ("ľł", "l"), ("ť", "t"), ("ďĎ", "d"),
)
_FOLD_MAP = {ord(ch): rep for chars, rep in _FOLD for ch in chars}

PLAYER_FIELDS = (
    "winningPlayerId", "losingPlayerId", "shootingPlayerId", "scoringPlayerId",
    "assist1PlayerId", "assist2PlayerId", "blockingPlayerId", "hittingPlayerId",
    "hitteePlayerId", "playerId", "committedByPlayerId", "drawnByPlayerId",
)


# ----------------------------------------------------------------- jq helpers

def alt(x, default):
    """jq `x // default`: the default replaces null and false, nothing else."""
    return default if (x is None or x is False) else x


def r4(x):
    return None if x is None else math.floor(x * 10000 + 0.5) / 10000


def r6(x):
    return None if x is None else math.floor(x * 1000000 + 0.5) / 1000000


def fmt_num(x):
    """jq `tostring` for a number: integer-valued doubles print without a fraction."""
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, int):
        return str(x)
    if isinstance(x, float) and x == math.floor(x) and abs(x) < 1e17:
        return str(int(x))
    return repr(x)


def jq_tostring(x):
    if x is None:
        return "null"
    if isinstance(x, str):
        return x
    if isinstance(x, (bool, int, float)):
        return fmt_num(x)
    return json.dumps(x, separators=(",", ":"))


def jq_tonumber(x):
    """jq `tonumber`; raises ValueError where jq raises."""
    if isinstance(x, bool) or x is None:
        raise ValueError("cannot be parsed as a number")
    if isinstance(x, (int, float)):
        return x
    if isinstance(x, str):
        try:
            return int(x)
        except ValueError:
            return float(x)
    raise ValueError("cannot be parsed as a number")


def try_number(x):
    try:
        return jq_tonumber(x)
    except ValueError:
        return None


def dig(obj, *path):
    """jq `.a.b.c` on possibly missing keys: null propagates."""
    for key in path:
        if not isinstance(obj, dict):
            return None
        obj = obj.get(key)
    return obj


# ------------------------------------------------------------ pure functions

def flip(zone):
    if zone == "O":
        return "D"
    if zone == "D":
        return "O"
    return zone


def play_seconds(play):
    mm, ss = play["timeInPeriod"].split(":")[:2]
    return (play["periodDescriptor"]["number"] - 1) * 1200 + jq_tonumber(mm) * 60 + jq_tonumber(ss)


def share(o, d):
    return (o / (o + d)) if (o + d) > 0 else None


def ozs_index(o, d, prior, mean_twin, mean_prior, k_shrink=K_SHRINK, prior_min=PRIOR_MIN, leak=False):
    """Returns (n, rel_twin, rel_prior, idx); idx is None under the leak guard or with no data."""
    n = o + d
    rel_twin = (o / n) - mean_twin if n > 0 else 0
    rel_prior = None
    if prior is not None and (prior[0] + prior[1]) >= prior_min:
        rel_prior = (prior[0] / (prior[0] + prior[1])) - mean_prior
    if leak or (n == 0 and rel_prior is None):
        idx = None
    else:
        idx = (n / (n + k_shrink)) * rel_twin + (k_shrink / (n + k_shrink)) * (rel_prior if rel_prior is not None else 0)
    return n, rel_twin, rel_prior, idx


def tercile(idx, cuts=CUTS):
    if idx is None:
        return None
    if idx < cuts[0]:
        return 0
    if idx < cuts[1]:
        return 1
    return 2


def tercile_label(ter):
    return {0: "low", 1: "mid", 2: "high"}.get(ter, "na")


def team_edge(team_share, opp_share):
    if team_share is None or opp_share is None:
        return None
    return team_share - opp_share


def missing_games(schedule, team, slate, last_d):
    """Scheduled, not postponed, regular-season games of `team` before the slate and after its last state game."""
    last = alt(last_d, "")
    count = 0
    for g in schedule:
        if g["ss"] == "OK" and (g["h"] == team or g["a"] == team) and g["d"] < slate and g["d"] > last:
            count += 1
    return count


def tail_prob(pmf, k):
    total = None
    for x in pmf[k:]:
        total = x if total is None else total + x
    return alt(total, 0)


def rungs(pmf, lo, hi):
    """[[k, P(X >= k)], ...] for k in lo..hi inclusive; [] when the pmf is null or false."""
    if pmf is None or pmf is False:
        return []
    return [[j, r6(tail_prob(pmf, j))] for j in range(lo, hi + 1)]


def select_hooks(sog_rungs, pts_rungs):
    floor_c = [x for x in sog_rungs if x[1] >= 0.9]
    ceil_c = [x for x in sog_rungs if x[1] <= 0.1]
    pts_c = [x for x in pts_rungs if x[1] <= 0.1]
    sog_floor = None
    if floor_c:
        best = max(floor_c, key=lambda x: x[0])
        sog_floor = {"rung": best[0], "side": "YES", "prot": True, "p": best[1]}
    sog_no = None
    if ceil_c:
        best = min(ceil_c, key=lambda x: x[0])
        sog_no = {"rung": best[0], "side": "NO", "prot": False, "p": r6(1 - best[1])}
    pts_floor = None
    if len(pts_rungs) > 0 and pts_rungs[0][1] >= 0.55:
        pts_floor = {"rung": 1, "side": "YES", "prot": True, "p": pts_rungs[0][1]}
    pts_no = None
    if pts_c:
        best = min(pts_c, key=lambda x: x[0])
        pts_no = {"rung": best[0], "side": "NO", "prot": False, "p": r6(1 - best[1])}
    return {"sog_floor": sog_floor, "sog_no_ceiling": sog_no, "pts_floor": pts_floor, "pts_no_ceiling": pts_no}


def sog_floor_rel_flag(sog_rungs, idx, cut=SOG_FLOOR_REL_CUT):
    """True when the skater has a shots rung at 90%+ and an (unrounded) index below the cut."""
    return any(x[1] >= 0.9 for x in sog_rungs) and idx is not None and idx < cut


def c_round(x):
    """jq `round` (C round): halves go away from zero."""
    return math.floor(x + 0.5) if x >= 0 else -math.floor(-x + 0.5)


def ascii_lower(s):
    """jq `ascii_downcase`: only A-Z change."""
    return s.translate(_ASCII_LOWER)


def fold_name(s):
    """Stage 5 `nk`: ASCII lower-case, fold the listed accented letters, keep a-z only.

    The table is copied from stage5_leg_annotate.jq character for character
    (t-caron folds to "t", d-caron in either case folds to "d")."""
    s = ascii_lower(s).translate(_FOLD_MAP)
    return "".join(ch for ch in s if "a" <= ch <= "z")


def map_team(code):
    """Kalshi / ESPN team codes -> league codes."""
    return TEAM_MAP.get(code, code)


def grade_hook(hook, actual, grade_status):
    if hook is None:
        return None
    out = dict(hook)
    if grade_status != "GRADED":
        out["hit"] = None
    elif hook["side"] == "YES":
        out["hit"] = 1 if actual >= hook["rung"] else 0
    else:
        out["hit"] = 1 if actual < hook["rung"] else 0
    return out


# ------------------------------------------------------------------- stage 1

def game_row(g):
    """Play-by-play JSON of one game -> game row (stage1_faceoffs.jq)."""
    hid = g["homeTeam"]["id"]
    roster = {}
    for r in g["rosterSpots"]:
        roster[jq_tostring(r["playerId"])] = {"sd": "h" if r["teamId"] == hid else "a", "pos": r["positionCode"]}

    events = []
    for p in g["plays"]:
        if dig(p, "periodDescriptor", "periodType") == "SO":
            continue
        det = p.get("details")
        if det is None:
            continue
        events.append({
            "k": p.get("typeDescKey"),
            "t": play_seconds(p),
            "v": alt(p.get("situationCode"), "1551") == "1551",
            "o": "h" if det.get("eventOwnerTeamId") == hid else "a",
            "z": alt(det.get("zoneCode"), "N"),
            "ps": [jq_tostring(det[f]) for f in PLAYER_FIELDS if det.get(f) is not None],
        })

    cur = None
    seen = {}
    counts = {}
    team = {"eO": 0, "eD": 0, "eN": 0, "xO": 0, "xD": 0, "xN": 0}
    for e in events:
        if e["k"] == "faceoff":
            zh = e["z"] if e["o"] == "h" else flip(e["z"])
            cur = {"t": e["t"], "zh": zh, "v": e["v"]}
            seen = {}
            tkey = ("e" if e["v"] else "x") + zh
            team[tkey] = team.get(tkey, 0) + 1
            for pid in e["ps"]:
                r = roster.get(pid)
                if r is not None and e["v"]:
                    z = zh if r["sd"] == "h" else flip(zh)
                    c = counts.setdefault(pid, {})
                    c["f" + z] = c.get("f" + z, 0) + 1
        if cur is not None and (e["t"] - cur["t"]) <= WINDOW_S:
            for pid in e["ps"]:
                if seen.get(pid):
                    continue
                r = roster.get(pid)
                if r is not None:
                    z = cur["zh"] if r["sd"] == "h" else flip(cur["zh"])
                    seen[pid] = True
                    ckey = ("t" if cur["v"] else "x") + z
                    c = counts.setdefault(pid, {})
                    c[ckey] = c.get(ckey, 0) + 1

    players = []
    for pid, r in roster.items():
        if r["pos"] == "G":
            continue
        c = counts.get(pid, {})
        players.append({
            "p": jq_tonumber(pid), "sd": r["sd"], "pg": "D" if r["pos"] == "D" else "F",
            "o": alt(c.get("tO"), 0), "d": alt(c.get("tD"), 0), "n": alt(c.get("tN"), 0),
            "xo": alt(c.get("xO"), 0), "xd": alt(c.get("xD"), 0),
            "fo": alt(c.get("fO"), 0), "fd": alt(c.get("fD"), 0),
        })
    return {
        "schema": GAME_SCHEMA, "id": g.get("id"), "d": g.get("gameDate"), "st": g.get("startTimeUTC"),
        "final": g.get("gameState") in ("OFF", "FINAL"),
        "h": g["homeTeam"]["abbrev"], "a": g["awayTeam"]["abbrev"], "T": team, "P": players,
    }


# ------------------------------------------------------------------- stage 2

def build_state(game_rows, prior_rows, cutoff):
    """Game rows + prior-season rows + cutoff date -> state rows (stage2_state.jq).

    Only final games dated strictly before the cutoff enter the state."""
    prior = {}
    for r in prior_rows:
        prior[jq_tostring(r["p"])] = {"oz": r["oz"], "dz": r["dz"], "pos": r.get("pos")}

    def used(g):
        return bool(alt(g.get("final"), False)) and alt(g.get("d"), "") < cutoff

    games = sorted([g for g in game_rows if used(g)], key=lambda g: (g["d"], g["id"]))
    skipped = len([g for g in game_rows if not used(g)])

    pl = {}
    tm = {}
    for g in games:
        for q in g["P"]:
            k = jq_tostring(q["p"])
            s = pl.get(k)
            if s is None:
                s = {"g": 0, "o": 0, "d": 0, "n": 0, "xo": 0, "xd": 0, "fo": 0, "fd": 0}
                pl[k] = s
            s["g"] += 1
            for f in ("o", "d", "n", "xo", "xd", "fo", "fd"):
                s[f] += q[f]
            s["pg"] = q["pg"]
            s["team"] = g["h"] if q["sd"] == "h" else g["a"]
            s["last_d"] = g["d"]
        for code, o_key, d_key in ((g["h"], "eO", "eD"), (g["a"], "eD", "eO")):
            t = tm.get(code)
            if t is None:
                t = {"g": 0, "o": 0, "d": 0, "n": 0}
                tm[code] = t
            t["g"] += 1
            t["o"] += g["T"][o_key]
            t["d"] += g["T"][d_key]
            t["n"] += g["T"]["eN"]
            t["last_d"] = g["d"]
            t["last_id"] = g["id"]

    def pos_mean(pg, pick):
        o = 0
        d = 0
        for k, s in pl.items():
            if s["pg"] != pg:
                continue
            pair = pick(k, s)
            if pair is None:
                continue
            o += pair[0]
            d += pair[1]
        m = share(o, d)
        return 0.5 if m is None else m

    def twin_pair(_k, s):
        return (s["o"], s["d"])

    def prior_pair(k, _s):
        p = prior.get(k)
        return None if p is None else (p["oz"], p["dz"])

    rows = [{
        "schema": STATE_SCHEMA, "row": "league", "cutoff": cutoff, "games": len(games),
        "first_game_date": games[0]["d"] if games else None,
        "last_game_date": games[-1]["d"] if games else None,
        "games_not_used": skipped, "K": K_SHRINK, "window_s": WINDOW_S, "prior_min": PRIOR_MIN,
        "cuts": list(CUTS), "team_edge_cuts": list(TEAM_EDGE_CUTS), "min_team_games": MIN_TEAM_GAMES,
        "thin_n": THIN_N,
        "pos_mean_twin": {"F": pos_mean("F", twin_pair), "D": pos_mean("D", twin_pair)},
        "pos_mean_prior": {"F": pos_mean("F", prior_pair), "D": pos_mean("D", prior_pair)},
    }]
    for k in sorted(pl, key=jq_tonumber):
        row = {"schema": STATE_SCHEMA, "row": "skater", "p": jq_tonumber(k)}
        row.update(pl[k])
        p = prior.get(k)
        row["prior"] = [p["oz"], p["dz"]] if p is not None else None
        rows.append(row)
    for k in sorted([k for k in prior if k not in pl], key=jq_tonumber):
        p = prior[k]
        rows.append({
            "schema": STATE_SCHEMA, "row": "skater", "p": jq_tonumber(k), "g": 0, "o": 0, "d": 0, "n": 0,
            "xo": 0, "xd": 0, "fo": 0, "fd": 0, "pg": "D" if p["pos"] == "D" else "F",
            "team": None, "last_d": None, "prior": [p["oz"], p["dz"]],
        })
    for code in sorted(tm):
        row = {"schema": STATE_SCHEMA, "row": "team", "team": code}
        row.update(tm[code])
        row["oz_share"] = share(tm[code]["o"], tm[code]["d"])
        rows.append(row)
    return rows


# ------------------------------------------------------------------- stage 3

def schedule_games(schedules):
    """Schedule files (in command-line order) -> regular-season games, last file wins, sorted by id."""
    by_id = {}
    for sched in schedules:
        for day in sched["gameWeek"]:
            for gm in day["games"]:
                if gm.get("gameType") != 2:
                    continue
                by_id[gm.get("id")] = {
                    "id": gm.get("id"), "d": day.get("date"), "st": gm.get("startTimeUTC"),
                    "h": dig(gm, "homeTeam", "abbrev"), "a": dig(gm, "awayTeam", "abbrev"),
                    "ss": alt(gm.get("gameScheduleState"), "OK"),
                }
    return [by_id[k] for k in sorted(by_id)]


def shadow_rows(state_rows, forecast, schedules, asof=None):
    """State + forecast + schedule files -> shadow rows (stage3_shadow.jq)."""
    league = [r for r in state_rows if r.get("row") == "league"][0]
    skaters = {jq_tostring(r["p"]): r for r in state_rows if r.get("row") == "skater"}
    teams = {r["team"]: r for r in state_rows if r.get("row") == "team"}
    if asof is None:
        asof = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    sch = schedule_games(schedules)
    by_gid = {jq_tostring(g["id"]): g for g in sch}
    slate = forecast["date"]
    leak = (league["cutoff"] > slate) or (alt(league.get("last_game_date"), "") >= slate)

    def tshare(code):
        t = teams.get(code)
        if t is not None and t["g"] >= league["min_team_games"]:
            return t["oz_share"]
        return None

    out = []
    for nk in sorted(forecast["players"]):
        v = forecast["players"][nk]
        k = jq_tostring(v.get("athlete_id"))
        g = by_gid.get(jq_tostring(v.get("event_id")))
        s = None if leak else skaters.get(k)     # leak guard: no state row is read at all
        if g is None:
            hm = None
        elif g["h"] == v.get("team"):
            hm = 1
        elif g["a"] == v.get("team"):
            hm = 0
        else:
            hm = None
        opp = g["a"] if hm == 1 else (g["h"] if hm == 0 else None)
        pg = alt(s.get("pg") if s is not None else None, "F")
        so = alt(s.get("o") if s is not None else None, 0)
        sd = alt(s.get("d") if s is not None else None, 0)
        prior = s.get("prior") if s is not None else None
        n, rt, rp, idx = ozs_index(so, sd, prior, league["pos_mean_twin"][pg], league["pos_mean_prior"][pg],
                                   league["K"], league["prior_min"], leak)
        ter = tercile(idx, league["cuts"])
        ts = None if leak else tshare(v.get("team"))
        osh = None if (leak or opp is None) else tshare(opp)
        edge = team_edge(ts, osh)
        miss = 0 if hm is None else missing_games(sch, v.get("team"), slate, dig(teams.get(v.get("team")), "last_d"))
        sr = rungs(alt(dig(v, "markets", "player_shots_on_goal", "pmf"), None), 1, 6)
        pr = rungs(alt(dig(v, "markets", "player_points", "pmf"), None), 1, 3)
        st = []
        if leak:
            st.append("LEAK_GUARD")
        if hm is None:
            st.append("NO_SCHEDULE")
        if (not leak) and idx is None:
            st.append("NO_DATA")
        if miss > 0:
            st.append("STALE_STATE")
        if idx is not None and n < league["thin_n"]:
            st.append("THIN")
        if s is not None and s.get("team") is not None and s.get("team") != v.get("team"):
            st.append("TEAM_CHANGED")
        if not st:
            st = ["OK"]
        lab = tercile_label(ter)
        fo_share = None
        if s is not None and (s["fo"] + s["fd"]) >= 30:
            fo_share = r4(s["fo"] / (s["fo"] + s["fd"]))
        out.append({
            "schema": SHADOW_SCHEMA, "slate": slate, "generated_at_utc": asof,
            "state_cutoff": league["cutoff"], "state_last_game_date": league.get("last_game_date"),
            "game_id": try_number(v.get("event_id")), "player_id": try_number(v.get("athlete_id")),
            "name_key": nk, "player": v.get("display"), "team": v.get("team"), "opp": opp, "is_home": hm,
            "start_utc": alt(g.get("st") if g is not None else None, None),
            "pos_group": pg, "games": alt(s.get("g") if s is not None else None, 0),
            "twin_oz": so, "twin_dz": sd, "twin_nz": alt(s.get("n") if s is not None else None, 0), "n_twin": n,
            "prior_oz": prior[0] if prior is not None else None,
            "prior_dz": prior[1] if prior is not None else None,
            "rel_twin": None if leak else r4(rt), "rel_prior": r4(rp), "ozs_idx": r4(idx),
            "ozs_tercile": ter, "ozs_label": lab, "cuts": league["cuts"],
            "sog_floor_rel_cut": SOG_FLOOR_REL_CUT, "fo_share": fo_share,
            "team_oz_share": r4(ts), "opp_oz_share": r4(osh), "team_edge": r4(edge),
            "team_games_missing": miss, "status": st,
            "flag_low_ozs_points_no_watch": ter == 0 and pg == "F",
            "flag_low_ozs_sog_floor_note": ter == 0,
            "flag_low_ozs_sog_floor_rel": sog_floor_rel_flag(sr, idx),
            "flag_home_edge_watch": hm == 1 and edge is not None and edge >= league["team_edge_cuts"][1],
            "sog_rungs": sr, "pts_rungs": pr, "hooks": select_hooks(sr, pr),
            "audit_note": ("OZS " + pg + " idx " + ("na" if idx is None else fmt_num(r4(idx))) + " " + lab
                           + " n=" + fmt_num(n) + " status " + ",".join(st) + " shadow-only"),
            "prob_delta": 0, "action": "none", "shadow_only": True,
        })
    return out


# ------------------------------------------------------------------- stage 4

def postmortem_rows(shadow, boxes, game_rows=()):
    """Shadow rows + box scores (+ optional stage-1 rows of the slate) -> graded rows (stage4_postmortem.jq)."""
    box_players = {}
    box_games = {}
    for b in boxes:
        gid = jq_tostring(b.get("id"))
        for side in ("homeTeam", "awayTeam"):
            for grp in ("forwards", "defense"):
                for q in (dig(b, "playerByGameStats", side, grp) or []):
                    box_players[gid + "_" + jq_tostring(q.get("playerId"))] = {
                        "sog": alt(q.get("sog"), 0), "pts": alt(q.get("points"), 0), "toi": alt(q.get("toi"), "0:00")}
        box_games[gid] = {"hg": dig(b, "homeTeam", "score"), "ag": dig(b, "awayTeam", "score"),
                          "final": b.get("gameState") in ("OFF", "FINAL")}
    realised = {}
    for g in game_rows:
        if g.get("schema") != GAME_SCHEMA:
            continue
        for q in g["P"]:
            realised[jq_tostring(g["id"]) + "_" + jq_tostring(q["p"])] = [q["o"], q["d"]]

    out = []
    for r in shadow:
        if r.get("schema") != SHADOW_SCHEMA:
            continue
        k = jq_tostring(r.get("game_id")) + "_" + jq_tostring(r.get("player_id"))
        b = box_players.get(k)
        gb = box_games.get(jq_tostring(r.get("game_id")))
        toi = None
        if b is not None:
            mm, ss = b["toi"].split(":")[:2]
            toi = jq_tonumber(mm) * 60 + jq_tonumber(ss)
        if gb is None or not gb["final"]:
            gs = "NO_BOX"
        elif b is None or toi == 0:
            gs = "DNP"
        else:
            gs = "GRADED"
        sog = alt(b["sog"] if b is not None else None, 0)
        pts = alt(b["pts"] if b is not None else None, 0)
        rl = realised.get(k)
        mg = None
        if gb is not None and gb["final"] and r.get("is_home") is not None:
            mg = gb["hg"] - gb["ag"] if r["is_home"] == 1 else gb["ag"] - gb["hg"]
        hooks = r.get("hooks") or {}
        graded = gs == "GRADED"
        out.append({
            "schema": PM_SCHEMA, "slate": r.get("slate"), "game_id": r.get("game_id"),
            "player_id": r.get("player_id"), "name_key": r.get("name_key"), "player": r.get("player"),
            "team": r.get("team"), "opp": r.get("opp"), "is_home": r.get("is_home"),
            "pos_group": r.get("pos_group"), "n_twin": r.get("n_twin"), "ozs_idx": r.get("ozs_idx"),
            "ozs_tercile": r.get("ozs_tercile"), "ozs_label": r.get("ozs_label"), "team_edge": r.get("team_edge"),
            "status": r.get("status"),
            "flag_low_ozs_points_no_watch": r.get("flag_low_ozs_points_no_watch"),
            "flag_low_ozs_sog_floor_note": r.get("flag_low_ozs_sog_floor_note"),
            "flag_low_ozs_sog_floor_rel": r.get("flag_low_ozs_sog_floor_rel"),
            "flag_home_edge_watch": r.get("flag_home_edge_watch"),
            "grade_status": gs,
            "sog": b["sog"] if graded else None, "points": b["pts"] if graded else None,
            "toi_s": toi if graded else None, "team_margin": mg,
            "graded": {
                "sog_floor": grade_hook(hooks.get("sog_floor"), sog, gs),
                "sog_no_ceiling": grade_hook(hooks.get("sog_no_ceiling"), sog, gs),
                "pts_floor": grade_hook(hooks.get("pts_floor"), pts, gs),
                "pts_no_ceiling": grade_hook(hooks.get("pts_no_ceiling"), pts, gs),
            },
            "real_oz": rl[0] if rl is not None else None, "real_dz": rl[1] if rl is not None else None,
            "shadow_only": True,
        })
    return out


# ------------------------------------------------------------------- stage 5

def annotate_legs(shadow, legs):
    """Shadow rows + leg rows (Kalshi tracker or Dabble layout) -> annotated legs (stage5_leg_annotate.jq).

    Join: folded player name, then the row whose team equals the mapped leg team
    (join "name_team"); if none matches and exactly one shadow row carries the
    name, that row is used (join "name_only"); otherwise no join (join null).
    Annotation only: prob_delta 0, action "none"."""
    by_name = {}
    leg_rows = []
    for r in list(shadow) + list(legs):
        if isinstance(r, dict) and r.get("schema") == SHADOW_SCHEMA:
            by_name.setdefault(fold_name(r["name_key"]), []).append(r)
        else:
            leg_rows.append(r)

    out = []
    for l in leg_rows:
        tm = map_team(alt(l.get("team"), ""))
        cands = alt(by_name.get(fold_name(alt(l.get("player"), ""))), [])
        same_team = [x for x in cands if x.get("team") == tm]
        m = same_team[0] if same_team else None
        if m is None or m is False:
            m = cands[0] if len(cands) == 1 else None
        if same_team:
            join = "name_team"
        elif len(cands) == 1:
            join = "name_only"
        else:
            join = None
        sd = ascii_lower(alt(l.get("side"), ""))
        ask = l.get("ask")
        bid = l.get("bid")
        tight = ask is not None and bid is not None and c_round((ask - bid) * 100) < 5
        a90 = ask is not None and c_round(ask * 100) >= 90
        flag = m is not None and bool(alt(m.get("flag_low_ozs_points_no_watch"), False))
        s1 = flag and l.get("market") == "player_points" and sd == "no" and a90 and tight
        prot = (sd != "yes") or ("PROT" in alt(l.get("ticker"), ""))

        def mv(key, default=None):
            return alt(m.get(key) if m is not None else None, default)

        note = "OZS no join" if m is None else m.get("audit_note")
        if s1:
            note += "; S1 watch, log only"
        if not prot:
            note += "; YES player prop outside a PROT series, standing rule requires PROT"
        out.append({
            "schema": LEG_SCHEMA, "leg": alt(l.get("leg"), alt(l.get("ticker"), "") + ":" + sd),
            "ticker": alt(l.get("ticker"), None), "logged_at": alt(l.get("logged_at"), None),
            "market": alt(l.get("market"), None), "side": sd, "threshold": alt(l.get("threshold"), None),
            "player": alt(l.get("player"), None), "team": tm, "ask": alt(ask, None), "bid": alt(bid, None),
            "joined": m is not None, "join": join, "game_id": mv("game_id"), "player_id": mv("player_id"),
            "pos_group": mv("pos_group"), "ozs_idx": mv("ozs_idx"), "ozs_tercile": mv("ozs_tercile"),
            "ozs_label": mv("ozs_label", "na"), "status": mv("status", ["NO_JOIN"]),
            "watch_s1": s1, "watch_s1_out_of_scope": flag and not s1,
            "yes_player_prop": sd == "yes", "prot_ok": prot, "audit_note": note,
            "prob_delta": 0, "action": "none", "shadow_only": True,
        })
    return out


# ----------------------------------------------------------------------- CLI

def load_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def emit(rows):
    for row in rows:
        sys.stdout.write(json.dumps(row, separators=(",", ":")) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-247 NHL-09 offensive-zone start shadow feed (shadow only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("games", help="play-by-play JSON files -> game rows")
    p1.add_argument("pbp", nargs="+")
    p2 = sub.add_parser("state", help="game rows + prior rows + cutoff -> state rows")
    p2.add_argument("--games", required=True)
    p2.add_argument("--prior", required=True)
    p2.add_argument("--cutoff", required=True, help="YYYY-MM-DD; only final games dated before it are used")
    p3 = sub.add_parser("shadow", help="state + forecast + schedule files -> shadow rows")
    p3.add_argument("--state", required=True)
    p3.add_argument("--pred", required=True)
    p3.add_argument("--schedule", nargs="*", default=[])
    p3.add_argument("--asof", default=None, help="fixed build stamp (UTC, ISO); default now")
    p4 = sub.add_parser("postmortem", help="shadow rows + box files -> graded rows")
    p4.add_argument("--shadow", required=True)
    p4.add_argument("--boxes", nargs="*", default=[])
    p4.add_argument("--games", default=None, help="optional stage-1 rows of the slate, for realised counts")
    p5 = sub.add_parser("annotate", help="shadow rows + leg rows -> annotated legs (pre-bet audit view)")
    p5.add_argument("--shadow", required=True)
    p5.add_argument("--legs", required=True)
    a = ap.parse_args(argv)

    if a.cmd == "games":
        emit(game_row(load_json(p)) for p in a.pbp)
    elif a.cmd == "state":
        emit(build_state(load_jsonl(a.games), load_jsonl(a.prior), a.cutoff))
    elif a.cmd == "shadow":
        emit(shadow_rows(load_jsonl(a.state), load_json(a.pred), [load_json(p) for p in a.schedule], a.asof))
    elif a.cmd == "postmortem":
        emit(postmortem_rows(load_jsonl(a.shadow), [load_json(p) for p in a.boxes],
                             load_jsonl(a.games) if a.games else ()))
    elif a.cmd == "annotate":
        emit(annotate_legs(load_jsonl(a.shadow), load_jsonl(a.legs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
