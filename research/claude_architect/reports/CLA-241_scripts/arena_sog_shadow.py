#!/usr/bin/env python3
"""CLA-241 prototype: NHL arena / official-scorer shots-on-goal factor (NHL-03).

STATUS: NOT EXECUTED. The research runner refused every python3 form, so this
file has never been run. The reference implementation is the four jq stage
bodies saved beside it (stage1_games.jq, stage2_state.jq, stage3_shadow.jq,
stage4_postmortem.jq); every number in the CLA-241 report came from them.
This module is a line-for-line port of those bodies. Before any other use run

    cd research/claude_architect/reports/CLA-241_scripts
    python3 -m unittest test_arena_sog_shadow -v

which asserts equality with the jq outputs stored in tests/expected_*.jsonl.

Research and shadow only. Files in, JSONL out. Opens no database, makes no
network call, imports nothing from production, and never changes a
probability, rung, stake or slip: every shadow row carries applied=false and
stake_usd_change=0.

Pipeline (same as the jq stages)
  1 games       goalie game logs (+ finished box files as a fallback) to one
                row per regular-season game: home and away shots on goal.
  2 state       as-of rink state at a cutoff date (games dated strictly
                before the cutoff): pooled home/road both-team shot means per
                team, raw log effect, shrunk effects at K=200 and K=82.
  3 shadow      one row per skater on the slate with a production SOG pmf:
                arena terms, bucket, rung ladder 1+..6+ with production and
                tilted probabilities, flags. Never applied.
  4 postmortem  shadow rows joined to settled box files: results per rung and
                how much of each 90%+ miss the arena term could explain.

CLI
  python3 arena_sog_shadow.py games --goalie-logs G1.json G2.json --boxes B*.json
  python3 arena_sog_shadow.py state --games g.jsonl --neutral neutral_sites.json --cutoff 2026-12-27
  python3 arena_sog_shadow.py shadow --state state.jsonl --pred nhl_2026-12-27.json \
      --schedule sched1.json sched2.json --neutral neutral_sites.json
  python3 arena_sog_shadow.py postmortem --state state.jsonl --shadow shadow.jsonl --boxes B*.json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from itertools import groupby

K = 200
K_ALT = 82
MIN_GAMES = 5
BUCKET_CUT = 0.008
SCHEMA_STATE = "cla241.state.v1"
SCHEMA_SHADOW = "cla241.nhl03.v1"
SCHEMA_PM = "cla241.nhl03.pm.v1"
MAX_RUNG = 6


# --------------------------------------------------------------------------
# jq-semantics helpers
# --------------------------------------------------------------------------

def _alt(a, b):
    """jq `a // b`: b when a is null or false."""
    return b if (a is None or a is False) else a


def _truthy(x):
    """jq truthiness: everything except null and false."""
    return not (x is None or x is False)


def _tostr(x):
    """jq `tostring` for the scalar types used here."""
    if isinstance(x, str):
        return x
    if x is None:
        return "null"
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, int):
        return str(x)
    if isinstance(x, float) and math.isfinite(x) and x == int(x):
        return str(int(x))
    return json.dumps(x)


def _tonum(s):
    """jq `tonumber`."""
    if isinstance(s, (int, float)) and not isinstance(s, bool):
        return s
    try:
        return int(s)
    except ValueError:
        return float(s)


def _jq_key(x):
    """Sort key reproducing jq ordering: null < false < true < numbers < strings."""
    if x is None:
        return (0, 0)
    if x is False:
        return (1, 0)
    if x is True:
        return (2, 0)
    if isinstance(x, (int, float)):
        return (3, x)
    if isinstance(x, str):
        return (4, x)
    raise TypeError("unsupported sort key type: %r" % (type(x),))


def _add(values):
    """jq `add`: left-to-right sum, null is the identity, empty gives null.

    A plain loop on purpose: Python 3.12+ `sum()` uses compensated summation
    for floats, which can differ from jq in the last bit and so flip a
    probability sitting exactly on a 0.90 / 0.95 / 0.98 boundary.
    """
    acc = None
    for x in values:
        if x is None:
            continue
        acc = x if acc is None else acc + x
    return acc


def _get(obj, *path):
    """Null-safe nested lookup, like jq `.a.b` on a null parent."""
    for k in path:
        if not isinstance(obj, dict):
            return None
        obj = obj.get(k)
    return obj


# --------------------------------------------------------------------------
# Stage 1: game shot table
# --------------------------------------------------------------------------

def build_games(goalie_rows, boxes):
    """Mirror of stage1_games.jq.

    goalie_rows: concatenated goalie game-log rows (gameId, gameDate,
      homeRoad, teamAbbrev, opponentTeamAbbrev, shotsAgainst).
    boxes: league box objects (id, gameDate, gameState, homeTeam.sog, ...).
    Home shots on goal are the road goalies' shots against, and the reverse.
    A finished box supplies a game only when the goalie log does not have it.
    """
    reg = [r for r in (goalie_rows or [])
           if isinstance(r, dict) and _tostr(r.get("gameId"))[4:6] == "02"]
    reg.sort(key=lambda r: _jq_key(r.get("gameId")))
    from_log = []
    for _gid, grp_iter in groupby(reg, key=lambda r: r.get("gameId")):
        grp = list(grp_iter)
        home = [r for r in grp if r.get("homeRoad") == "H"]
        road = [r for r in grp if r.get("homeRoad") == "R"]
        first = grp[0]
        row = {
            "g": first.get("gameId"),
            "s": _tonum(_tostr(first.get("gameId"))[0:4]),
            "d": first.get("gameDate"),
            "H": _alt(home[0].get("teamAbbrev") if home else None,
                      road[0].get("opponentTeamAbbrev") if road else None),
            "A": _alt(road[0].get("teamAbbrev") if road else None,
                      home[0].get("opponentTeamAbbrev") if home else None),
            "sh": _add(r.get("shotsAgainst") for r in road),
            "sa": _add(r.get("shotsAgainst") for r in home),
            "src": "goalie_log",
        }
        if row["sh"] is None or row["sa"] is None or row["H"] is None or row["A"] is None:
            continue
        from_log.append(row)

    have = {_tostr(r["g"]) for r in from_log}
    from_box = []
    for b in (boxes or []):
        if not isinstance(b, dict) or "homeTeam" not in b:
            continue
        if b.get("gameState") not in ("OFF", "FINAL"):
            continue
        bid = _tostr(b.get("id"))
        if bid[4:6] != "02" or bid in have:
            continue
        row = {
            "g": b.get("id"),
            "s": _tonum(bid[0:4]),
            "d": b.get("gameDate"),
            "H": _get(b, "homeTeam", "abbrev"),
            "A": _get(b, "awayTeam", "abbrev"),
            "sh": _get(b, "homeTeam", "sog"),
            "sa": _get(b, "awayTeam", "sog"),
            "src": "box",
        }
        if row["sh"] is None or row["sa"] is None:
            continue
        from_box.append(row)
    # jq unique_by(.g): stable sort by g, keep the first of each g
    from_box.sort(key=lambda r: _jq_key(r["g"]))
    uniq = []
    seen = set()
    for r in from_box:
        if r["g"] in seen:
            continue
        seen.add(r["g"])
        uniq.append(r)

    rows = from_log + uniq
    rows.sort(key=lambda r: (_jq_key(r["d"]), _jq_key(r["g"])))
    return rows


# --------------------------------------------------------------------------
# Stage 2: as-of rink state
# --------------------------------------------------------------------------

def raw_effect(hn, ht, rn, rt):
    """ln(home both-team shot mean / road both-team shot mean); None if thin."""
    hn = _alt(hn, 0)
    rn = _alt(rn, 0)
    if hn < MIN_GAMES or rn < MIN_GAMES:
        return None
    return math.log((ht / hn) / (rt / rn))


def shrink(raw, hn, rn, k):
    """raw * n / (n + k) with n the harmonic game count; 0 when raw is None."""
    if raw is None:
        return 0
    n = 2 * hn * rn / (hn + rn)
    return raw * n / (n + k)


def _sd(values):
    values = list(values)
    if len(values) < 2:
        return 0
    m = _add(values) / len(values)
    return math.sqrt(_add((x - m) * (x - m) for x in values) / (len(values) - 1))


def build_state(games, neutral_ids, cutoff):
    """Mirror of stage2_state.jq. Returns [league row] + rink rows by team.

    Only games dated strictly before `cutoff` are used. Neutral-site games
    are left out of the shot sums but still count for last_d and cur_games.
    """
    nm = {_tostr(i) for i in (neutral_ids or [])}
    prior = [g for g in games
             if isinstance(g, dict) and "sh" in g and _jq_key(g.get("d")) < _jq_key(cutoff)]
    prior.sort(key=lambda g: (_jq_key(g.get("d")), _jq_key(g.get("g"))))
    used = [g for g in prior if _tostr(g.get("g")) not in nm]
    if not used:
        raise ValueError("no non-neutral games dated before the cutoff %r" % (cutoff,))
    cur_season = max(g.get("s") for g in prior)

    st = {}
    for x in used:
        s = _tostr(x.get("s"))
        tot = x["sh"] + x["sa"]
        h = st.setdefault(x["H"], {})
        h["hn"] = _alt(h.get("hn"), 0) + 1
        h["ht"] = _alt(h.get("ht"), 0) + tot
        hb = h.setdefault("by", {}).setdefault(s, {})
        hb["hn"] = _alt(hb.get("hn"), 0) + 1
        hb["ht"] = _alt(hb.get("ht"), 0) + tot
        a = st.setdefault(x["A"], {})
        a["rn"] = _alt(a.get("rn"), 0) + 1
        a["rt"] = _alt(a.get("rt"), 0) + tot
        ab = a.setdefault("by", {}).setdefault(s, {})
        ab["rn"] = _alt(ab.get("rn"), 0) + 1
        ab["rt"] = _alt(ab.get("rt"), 0) + tot

    lg = {}
    for x in prior:
        for t in (x["H"], x["A"]):
            e = lg.setdefault(t, {})
            e["last_d"] = x.get("d")
        if x.get("s") == cur_season:
            for t in (x["H"], x["A"]):
                lg[t]["cur"] = _alt(lg[t].get("cur"), 0) + 1

    rinks = []
    for t, v in st.items():
        hn = _alt(v.get("hn"), 0)
        rn = _alt(v.get("rn"), 0)
        raw = raw_effect(hn, v.get("ht"), rn, v.get("rt"))
        bys = {}
        for s, b in (_alt(v.get("by"), {})).items():
            bys[s] = raw_effect(b.get("hn"), b.get("ht"), b.get("rn"), b.get("rt"))
        if raw is None:
            same = 0
        else:
            same = len([1 for r in bys.values() if r is not None and ((r > 0) == (raw > 0))])
        rinks.append({
            "kind": "rink",
            "cutoff": cutoff,
            "team": t,
            "nh": hn,
            "nr": rn,
            "home_mean": (v["ht"] / hn) if hn > 0 else None,
            "road_mean": (v["rt"] / rn) if rn > 0 else None,
            "raw": raw,
            "n_eff": (2 * hn * rn / (hn + rn)) if (hn > 0 and rn > 0) else 0,
            "e200": shrink(raw, hn, rn, K),
            "e82": shrink(raw, hn, rn, K_ALT),
            "thin": raw is None,
            "raw_by_season": bys,
            "seasons_same_sign": same,
            "seasons_rated": len([1 for r in bys.values() if r is not None]),
            "last_d": _get(lg, t, "last_d"),
            "cur_games": _alt(_get(lg, t, "cur"), 0),
        })
    rinks.sort(key=lambda r: _jq_key(r["team"]))

    league = {
        "kind": "league",
        "schema": SCHEMA_STATE,
        "cutoff": cutoff,
        "season": cur_season,
        "n_games": len(used),
        "n_neutral_excluded": len(prior) - len(used),
        "first_d": used[0].get("d"),
        "last_d": prior[-1].get("d"),
        "mean_T": _add(g["sh"] + g["sa"] for g in used) / len(used),
        "K": K,
        "K_alt": K_ALT,
        "min_games": MIN_GAMES,
        "bucket_cut": BUCKET_CUT,
        "n_rinks": len(rinks),
        "sd_e200": _sd(r["e200"] for r in rinks),
        "sd_e82": _sd(r["e82"] for r in rinks),
    }
    return [league] + rinks


# --------------------------------------------------------------------------
# pmf helpers
# --------------------------------------------------------------------------

def tilt(pmf, v):
    """Mass-preserving exponential tilt: w[x] = p[x] * exp(x * v), rescaled so
    the total mass stays sum(p). At v = 0 it returns p (to the last bit when
    the pmf sums to exactly 1; within one rounding step otherwise)."""
    z0 = _add(pmf)
    w = [p * math.exp(x * v) for x, p in enumerate(pmf)]
    zv = _add(w)
    return [wi * z0 / zv for wi in w]


def p_ge(pmf, k):
    """P(X >= k) = 1 - sum(pmf[0:k]), left-to-right sum as in jq."""
    return 1 - _add(pmf[0:k])


def mean(pmf):
    return _add(x * p for x, p in enumerate(pmf))


def band_of(q):
    """Band of a leg-side probability."""
    if q >= 0.98:
        return "98+"
    if q >= 0.95:
        return "95-98"
    if q >= 0.90:
        return "90-95"
    return None


def bucket_of(v_own_k82, used=True, cut=BUCKET_CUT):
    """Arena bucket on the own-rate form at K=82; both cuts are inclusive."""
    if not used:
        return "na"
    if v_own_k82 <= (0 - cut):
        return "low"
    if v_own_k82 >= cut:
        return "high"
    return "mid"


def verdict_of(share):
    if share is None:
        return None
    if share < 0.1:
        return "ARENA_NOT_MATERIAL"
    if share < 0.25:
        return "ARENA_MINOR"
    return "ARENA_POSSIBLE"


# --------------------------------------------------------------------------
# Stage 3: shadow feed
# --------------------------------------------------------------------------

def _rk(r):
    if r is None:
        return None
    return {
        "nh": r.get("nh"),
        "nr": r.get("nr"),
        "raw": r.get("raw"),
        "e200": r.get("e200"),
        "e82": r.get("e82"),
        "seasons_same_sign": r.get("seasons_same_sign"),
        "seasons_rated": r.get("seasons_rated"),
    }


def _schedule_games(schedules):
    out = []
    for sch in (schedules or []):
        if not isinstance(sch, dict) or "gameWeek" not in sch:
            continue
        for wk in (sch.get("gameWeek") or []):
            d = wk.get("date")
            for g in (wk.get("games") or []):
                out.append({
                    "id": g.get("id"),
                    "d": d,
                    "st": g.get("startTimeUTC"),
                    "venue": _alt(_get(g, "venue", "default"), None),
                    "neu": g.get("neutralSite") is True,
                    "H": _get(g, "homeTeam", "abbrev"),
                    "A": _get(g, "awayTeam", "abbrev"),
                    "sched": _alt(g.get("gameScheduleState"), "OK"),
                    "gt": g.get("gameType"),
                })
    out.sort(key=lambda g: _jq_key(g["id"]))
    uniq = []
    seen = set()
    for g in out:
        if g["id"] in seen:
            continue
        seen.add(g["id"])
        uniq.append(g)
    return uniq


def _utc_now_string():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_shadow(state_rows, forecast, schedules, neutral_ids, now_utc=None):
    """Mirror of stage3_shadow.jq. One row per skater with a SOG pmf."""
    league = None
    rink = {}
    for r in state_rows:
        if not isinstance(r, dict):
            continue
        if r.get("kind") == "league" and league is None:
            league = r
        elif r.get("kind") == "rink":
            rink[r.get("team")] = r
    if league is None:
        raise ValueError("state has no league row")
    nm = {_tostr(i) for i in (neutral_ids or [])}
    sched = _schedule_games(schedules)
    sm = {}
    for g in sched:
        sm[_tostr(g["id"])] = g
    slate = forecast.get("date")
    okcut = _jq_key(league.get("cutoff")) <= _jq_key(slate)
    gen = forecast["generated"][0:19] + "Z"
    nowz = now_utc if now_utc is not None else _utc_now_string()
    cut = league.get("bucket_cut", BUCKET_CUT)

    def missing(t):
        rt = rink.get(t)
        if rt is None:
            return None
        last_d = _alt(rt.get("last_d"), "0000")
        n = 0
        for g in sched:
            if (g["gt"] == 2 and g["sched"] == "OK" and (g["H"] == t or g["A"] == t)
                    and _jq_key(g["d"]) < _jq_key(slate) and _jq_key(g["d"]) > _jq_key(last_d)):
                n += 1
        return n

    rows = []
    for key, pl in (forecast.get("players") or {}).items():
        m = _alt(_get(pl, "markets", "player_shots_on_goal"), None)
        if m is None or not isinstance(m, dict):
            continue
        p = m.get("pmf")
        if not isinstance(p, list) or len(p) <= 1:
            continue
        eid = _tostr(pl.get("event_id"))
        g = sm.get(eid)
        team = pl.get("team")
        neu = bool(g is not None and (g["neu"] or (eid in nm)))
        home = None if g is None else (team == g["H"])
        r_h = rink.get(g["H"]) if g is not None else None
        r_a = rink.get(g["A"]) if g is not None else None
        if g is None:
            status = "NO_SCHEDULE"
        elif not okcut:
            status = "LEAK_GUARD"
        elif team != g["H"] and team != g["A"]:
            status = "TEAM_MISMATCH"
        elif neu:
            status = "NEUTRAL_SITE"
        elif (r_h is None or r_a is None
              or _truthy(r_h.get("thin")) or _truthy(r_a.get("thin"))):
            status = "THIN_STATE"
        else:
            status = "OK"
        use = status in ("OK", "THIN_STATE")
        e_h = _alt(_get(r_h, "e200"), 0) if use else 0
        e_a = _alt(_get(r_a, "e200"), 0) if use else 0
        e_h82 = _alt(_get(r_h, "e82"), 0) if use else 0
        e_a82 = _alt(_get(r_a, "e82"), 0) if use else 0
        vm = 0.5 * (e_h - e_a)
        vm82 = 0.5 * (e_h82 - e_a82)
        vo = (0.5 * e_h) if home is True else (e_h - 0.5 * e_a)
        vo82 = (0.5 * e_h82) if home is True else (e_h82 - 0.5 * e_a82)
        bucket = bucket_of(vo82, use, cut)
        pt = tilt(p, vm)
        pt2 = tilt(p, vo82)

        rungs = []
        for k in range(1, MAX_RUNG + 1):
            if not (k < len(p)):
                continue
            y = p_ge(p, k)
            yt = p_ge(pt, k)
            yt2 = p_ge(pt2, k)
            if y >= 0.9:
                cls = "floor"
            elif y <= 0.1:
                cls = "ceiling"
            else:
                cls = "mid"
            if cls == "floor":
                bd = band_of(y)
            elif cls == "ceiling":
                bd = band_of(1 - y)
            else:
                bd = None
            if (y >= 0.9) != (yt >= 0.9):
                cross = "floor_added" if yt >= 0.9 else "floor_removed"
            elif (y <= 0.1) != (yt <= 0.1):
                cross = "ceiling_added" if yt <= 0.1 else "ceiling_removed"
            else:
                cross = None
            rungs.append({
                "k": k,
                "dabble_line": k - 0.5,
                "p_yes": y,
                "p_no": 1 - y,
                "p_yes_tilt": yt,
                "p_yes_tilt_own82": yt2,
                "class": cls,
                "band": bd,
                "tilt_cross_90": cross,
                "shadow_flag": ("ARENA_CEILING_HIGH"
                                if (cls == "ceiling" and bd == "90-95" and bucket == "high")
                                else None),
            })

        tm = None if g is None else missing(team)
        om = None if g is None else missing(g["A"] if home is True else g["H"])
        # jq: strings sort after null, so a null start time counts as "late"
        late = bool(g is not None and _jq_key(gen) >= _jq_key(g["st"]))
        flags = []
        if neu:
            flags.append("ARENA_NEUTRAL_SITE")
        if status == "THIN_STATE":
            flags.append("ARENA_THIN_STATE")
        if _alt(tm, 0) > 0 or _alt(om, 0) > 0:
            flags.append("ARENA_STALE_STATE")
        if late:
            flags.append("ARENA_FORECAST_AFTER_START")
        if (use and g is not None and r_h is not None
                and _jq_key(r_h.get("seasons_same_sign")) < _jq_key(r_h.get("seasons_rated"))):
            flags.append("ARENA_SIGN_NOT_STEADY")
        if any(q["shadow_flag"] is not None for q in rungs):
            flags.append("ARENA_CEILING_HIGH")

        if g is None:
            opp = None
        elif home is True:
            opp = g["A"]
        else:
            opp = g["H"]
        rows.append({
            "schema": SCHEMA_SHADOW,
            "generated_at_utc": nowz,
            "forecast_generated_utc": gen,
            "slate_date": slate,
            "game_id": eid,
            "start_utc": _alt(g["st"], None) if g is not None else None,
            "venue": _alt(g["venue"], None) if g is not None else None,
            "home": _alt(g["H"], None) if g is not None else None,
            "away": _alt(g["A"], None) if g is not None else None,
            "neutral_site": neu,
            "athlete_id": _tostr(pl.get("athlete_id")),
            "player": pl.get("display"),
            "player_key": key,
            "team": team,
            "opp": opp,
            "is_home": home,
            "status": status,
            "flags": flags,
            "state_cutoff": league.get("cutoff"),
            "state_last_game_d": league.get("last_d"),
            "home_rink": None if g is None else _rk(r_h),
            "away_rink": None if g is None else _rk(r_a),
            "arena_e_home": e_h,
            "arena_e_away": e_a,
            "arena_v_matchup": vm,
            "arena_v_own": vo,
            "arena_v_matchup_k82": vm82,
            "arena_v_own_k82": vo82,
            "arena_bucket": bucket,
            "team_games_missing": tm,
            "opp_games_missing": om,
            "stat": "shots_on_goal",
            "model_family": _alt(m.get("family"), None),
            "prod_flags": _alt(m.get("flags"), []),
            "sog_mean_prod": mean(p),
            "sog_mean_tilt": mean(pt),
            "rungs": rungs,
            "kalshi_sog_series_seen": False,
            "prot_required_on_yes": True,
            "applied": False,
            "stake_usd_change": 0,
        })

    rows.sort(key=lambda r: (_jq_key(r["game_id"]), _jq_key(r["team"]), _jq_key(r["player_key"])))
    return rows


# --------------------------------------------------------------------------
# Stage 4: post-mortem
# --------------------------------------------------------------------------

def _secs(t):
    if t is None:
        return 0
    parts = t.split(":")
    return _tonum(parts[0]) * 60 + _tonum(parts[1])


def build_postmortem(state_rows, shadow_rows, boxes):
    """Mirror of stage4_postmortem.jq. Rows keep the order of shadow_rows."""
    league = None
    for r in state_rows:
        if isinstance(r, dict) and r.get("kind") == "league":
            league = r
            break
    if league is None:
        raise ValueError("state has no league row")
    mean_t = league["mean_T"]

    bx = {}
    for b in (boxes or []):
        if not isinstance(b, dict) or "playerByGameStats" not in b:
            continue
        pl = {}
        for side in ("homeTeam", "awayTeam"):
            team_stats = _get(b, "playerByGameStats", side)
            for grp in ("forwards", "defense"):
                for p in (_get(team_stats, grp) or []):
                    pl[_tostr(p.get("playerId"))] = {"sog": p.get("sog"), "toi": p.get("toi")}
        bx[_tostr(b.get("id"))] = {
            "state": b.get("gameState"),
            "T": _alt(_get(b, "homeTeam", "sog"), 0) + _alt(_get(b, "awayTeam", "sog"), 0),
            "pl": pl,
        }

    out = []
    for r in shadow_rows:
        if not isinstance(r, dict) or r.get("schema") != SCHEMA_SHADOW:
            continue
        b = bx.get(r.get("game_id"))
        pb = None if b is None else b["pl"].get(r.get("athlete_id"))
        if b is None or (b["state"] != "OFF" and b["state"] != "FINAL"):
            st = "NO_BOX"
        elif pb is None or _secs(pb.get("toi")) == 0:
            st = "DNP"
        else:
            st = "GRADED"
        act = pb.get("sog") if st == "GRADED" else None
        sh200 = r["sog_mean_prod"] * (math.exp(r["arena_v_own"]) - 1)
        sh82 = r["sog_mean_prod"] * (math.exp(r["arena_v_own_k82"]) - 1)

        rg = []
        for q in r["rungs"]:
            cls = q["class"]
            yh = None if act is None else (act >= q["k"])
            if yh is None or cls == "mid":
                lh = None
            elif cls == "floor":
                lh = yh
            else:
                lh = not yh
            if lh is False:
                mm = (q["k"] - act) if cls == "floor" else (act - q["k"] + 1)
            else:
                mm = None
            if mm is None:
                share = None
            else:
                x = (0 - sh82) if cls == "floor" else sh82
                if x < 0:
                    x = 0
                share = x / mm
                if share > 1:
                    share = 1
            rg.append({
                "k": q["k"],
                "class": cls,
                "band": q.get("band"),
                "p_yes": q.get("p_yes"),
                "p_yes_tilt": q.get("p_yes_tilt"),
                "p_yes_tilt_own82": q.get("p_yes_tilt_own82"),
                "shadow_flag": q.get("shadow_flag"),
                "tilt_cross_90": q.get("tilt_cross_90"),
                "yes_hit": yh,
                "leg_hit": lh,
                "miss_margin_shots": mm,
                "arena_share_of_miss": share,
                "arena_verdict": verdict_of(share),
            })

        out.append({
            "schema": SCHEMA_PM,
            "slate_date": r.get("slate_date"),
            "game_id": r.get("game_id"),
            "home": r.get("home"),
            "away": r.get("away"),
            "athlete_id": r.get("athlete_id"),
            "player": r.get("player"),
            "team": r.get("team"),
            "is_home": r.get("is_home"),
            "status": st,
            "grade_feed": "league_box",
            "actual_sog": act,
            "toi_sec": None if pb is None else _secs(pb.get("toi")),
            "sog_mean_prod": r.get("sog_mean_prod"),
            "arena_bucket": r.get("arena_bucket"),
            "arena_v_own": r.get("arena_v_own"),
            "arena_v_own_k82": r.get("arena_v_own_k82"),
            "arena_v_matchup": r.get("arena_v_matchup"),
            "arena_shift_shots": sh200,
            "arena_shift_shots_k82": sh82,
            "game_sog_total": None if b is None else b["T"],
            "league_mean_total": mean_t,
            "game_total_dev_shots": None if b is None else (b["T"] - mean_t),
            "arena_expected_total_shift_shots": mean_t * (math.exp(r["arena_v_matchup"]) - 1),
            "n_floor_legs": len([1 for q in rg if q["class"] == "floor" and q["leg_hit"] is not None]),
            "n_floor_miss": len([1 for q in rg if q["class"] == "floor" and q["leg_hit"] is False]),
            "n_ceiling_legs": len([1 for q in rg if q["class"] == "ceiling" and q["leg_hit"] is not None]),
            "n_ceiling_miss": len([1 for q in rg if q["class"] == "ceiling" and q["leg_hit"] is False]),
            "rungs": rg,
            "applied": False,
        })
    return out


# --------------------------------------------------------------------------
# File helpers and CLI
# --------------------------------------------------------------------------

def read_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def read_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _norm(obj):
    """Print whole-number floats as integers, as jq does (57.0 -> 57)."""
    if isinstance(obj, bool):
        return obj
    if isinstance(obj, float):
        if math.isfinite(obj) and abs(obj) < 1e17 and obj == int(obj):
            return int(obj)
        return obj
    if isinstance(obj, list):
        return [_norm(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _norm(v) for k, v in obj.items()}
    return obj


def _emit(rows, out=None):
    out = out or sys.stdout
    for r in rows:
        out.write(json.dumps(_norm(r), separators=(",", ":"), ensure_ascii=False))
        out.write("\n")


def _neutral_ids(path):
    if not path:
        return []
    return read_json(path).get("neutral_game_ids") or []


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-241 arena SOG shadow prototype (never applied)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("games", help="stage 1: game shot table")
    a.add_argument("--goalie-logs", nargs="*", default=[], help="goalie game-log JSON arrays")
    a.add_argument("--boxes", nargs="*", default=[], help="league box JSON files")

    a = sub.add_parser("state", help="stage 2: as-of rink state")
    a.add_argument("--games", required=True, help="stage 1 JSONL")
    a.add_argument("--neutral", default=None, help="JSON with neutral_game_ids")
    a.add_argument("--cutoff", required=True, help="YYYY-MM-DD; games dated before it are used")

    a = sub.add_parser("shadow", help="stage 3: shadow feed for one slate")
    a.add_argument("--state", required=True, help="stage 2 JSONL")
    a.add_argument("--pred", required=True, help="data/predictions/nhl_<date>.json")
    a.add_argument("--schedule", nargs="*", default=[], help="league schedule JSON files")
    a.add_argument("--neutral", default=None, help="JSON with neutral_game_ids")

    a = sub.add_parser("postmortem", help="stage 4: post-mortem for a settled slate")
    a.add_argument("--state", required=True, help="stage 2 JSONL used for the slate")
    a.add_argument("--shadow", required=True, help="stage 3 JSONL")
    a.add_argument("--boxes", nargs="*", default=[], help="league box JSON files")

    args = ap.parse_args(argv)
    if args.cmd == "games":
        goalie_rows = []
        for path in args.goalie_logs:
            data = read_json(path)
            if isinstance(data, list):
                goalie_rows.extend(data)
        boxes = [read_json(path) for path in args.boxes]
        _emit(build_games(goalie_rows, boxes))
    elif args.cmd == "state":
        _emit(build_state(read_jsonl(args.games), _neutral_ids(args.neutral), args.cutoff))
    elif args.cmd == "shadow":
        schedules = [read_json(path) for path in args.schedule]
        _emit(build_shadow(read_jsonl(args.state), read_json(args.pred), schedules,
                           _neutral_ids(args.neutral)))
    elif args.cmd == "postmortem":
        boxes = [read_json(path) for path in args.boxes]
        _emit(build_postmortem(read_jsonl(args.state), read_jsonl(args.shadow), boxes))
    return 0


if __name__ == "__main__":
    sys.exit(main())
