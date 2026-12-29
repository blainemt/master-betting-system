#!/usr/bin/env python3
"""CLA-242 prototype: PP1 time-on-ice share (catalog NHL-04). SHADOW ONLY.

Port of the six jq stages saved beside this file:
  stage_a  ESPN NHL summary            -> one game row with per-skater power-play seconds
  stage_b  game rows + slate rows      -> strictly-prior ("as-of") features per skater
  stage_c  stage-B rows                -> player shadow rows   (schema cla242.nhl04.v1)
  stage_d  player rows + leg quotes    -> leg shadow rows      (schema cla242.nhl04.leg.v1)
  stage_e  leg/player rows + slips     -> slip audit rows      (schema cla242.nhl04.slip.v1)
  stage_f  graded leg shadow rows      -> post-mortem rows     (schema cla242.nhl04.pm.v1)

NOT EXECUTED in the research runner (python3 is refused there). The jq outputs are the
reference: tests/out_stage_*.jsonl for the fixtures and the real-data files in this folder.
Run first:  python3 pp1_toi_share.py --selftest tests
            python3 -m unittest test_pp1_toi_share -v

Reads JSON / JSONL files only. Never opens SQLite, never touches the network, never prices,
gates, stakes or places anything. Every output row carries promoted=false and action="NONE".
"""
from __future__ import annotations

import argparse
import calendar
import json
import math
import os
import sys
import time
from itertools import groupby

SCHEMA_PLAYER = "cla242.nhl04.v1"
SCHEMA_LEG = "cla242.nhl04.leg.v1"
SCHEMA_SLIP = "cla242.nhl04.slip.v1"
SCHEMA_PM = "cla242.nhl04.pm.v1"
TEAMS = ("ANA", "BOS", "BUF", "CAR", "CBJ", "CGY", "CHI", "COL", "DAL", "DET", "EDM", "FLA", "LA", "MIN", "MTL", "NJ",
         "NSH", "NYI", "NYR", "OTT", "PHI", "PIT", "SEA", "SJ", "STL", "TB", "TOR", "UTA", "VAN", "VGK", "WPG", "WSH")
PP1_SHARE, PP2_SHARE, STAR_SHARE, ROLE_DELTA = 0.45, 0.15, 0.80, 0.25
MIN_PRIOR_GAMES = 5
EDGES = (0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85)
SHRINK_K = 20
SOURCE_PRI = {"replay_game": 1, "replay_placed": 2, "replay_leg": 3, "slate_forecast": 4}
SERIES_STAT = {"KXNHLPTS": "points", "KXNHLGOAL": "goals", "KXNHLAST": "assists"}
APPLIES_TO = ["kalshi:KXNHLPTS", "kalshi:KXNHLGOAL", "kalshi:KXNHLAST", "dabble:player_points",
              "dabble:player_goals", "audit:prebet", "audit:postmortem"]
REPLACEMENT_RULE = ("at an exposure cap pick a different player outside every exposure_group "
                    "already on the slip; never a tighter rung")


# ----------------------------------------------------------------------------- jq semantics
def alt(*vals):
    """jq `a // b // c`: first value that is neither None nor False, else the last one."""
    for v in vals[:-1]:
        if v is not None and v is not False:
            return v
    return vals[-1]


def jadd(xs):
    """jq `add`: plain left fold, None for an empty list (no compensated summation)."""
    acc = None
    for x in xs:
        acc = x if acc is None else acc + x
    return acc


def jkey(v):
    """jq sort order: null < false < true < numbers < strings (code point) < arrays < objects."""
    if v is None:
        return (0, 0)
    if v is False:
        return (1, 0)
    if v is True:
        return (2, 0)
    if isinstance(v, (int, float)):
        return (3, v)
    if isinstance(v, str):
        return (4, v)
    if isinstance(v, (list, tuple)):
        return (5, [jkey(x) for x in v])
    return (6, [(k, jkey(v[k])) for k in sorted(v)])


def group_by(xs, f):
    ys = sorted(xs, key=lambda x: jkey(f(x)))  # stable, like jq
    return [list(g) for _, g in groupby(ys, key=lambda x: jkey(f(x)))]


def unique(xs):
    return [next(g) for _, g in groupby(sorted(xs, key=jkey), key=jkey)]


def unique_by(xs, f):
    return [g[0] for g in group_by(xs, f)]


def max_by(xs, f):
    """jq max_by: the LAST maximal element; None for an empty list."""
    best, bk = None, None
    for i, x in enumerate(xs):
        k = jkey(f(x))
        if i == 0 or k >= bk:
            best, bk = x, k
    return best


def min_by(xs, f):
    """jq min_by: the FIRST minimal element; None for an empty list."""
    best, bk = None, None
    for i, x in enumerate(xs):
        k = jkey(f(x))
        if i == 0 or k < bk:
            best, bk = x, k
    return best


def jindex(xs, v):
    for i, x in enumerate(xs):
        if x == v and isinstance(x, bool) == isinstance(v, bool):
            return i
    return None


def jq_round(x):
    """C round(), as jq `round`: half away from zero. Python round() is banker's rounding."""
    f = math.floor(x)
    d = x - f
    if d > 0.5 or (d == 0.5 and x > 0):
        return f + 1
    return f


def r4(x):
    return None if x is None else jq_round(x * 10000) / 10000


def r3(x):
    return None if x is None else jq_round(x * 1000) / 1000


def from_iso(s):
    return calendar.timegm(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ"))


def to_iso(ts):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def pt_date(ts):
    """Pacific-standard slate date of an epoch second (jq: ts - 28800 | strftime)."""
    return time.strftime("%Y-%m-%d", time.gmtime(ts - 28800))


def _tonum(v):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return v
    try:
        return int(v)
    except ValueError:
        return float(v)


# ----------------------------------------------------------------------------- name keys
_FOLD = {}
for _chars, _rep in (("éèêëěÉ", "e"), ("áàâäåÁÅ", "a"), ("íìîï", "i"), ("óòôöøÖ", "o"), ("úùûüů", "u"), ("ýÿ", "y"),
                     ("čćçČ", "c"), ("šśŠ", "s"), ("žźŽ", "z"), ("ňñ", "n"), ("řŘ", "r"), ("ťď", "t"), ("ľł", "l")):
    for _ch in _chars:
        _FOLD[ord(_ch)] = _rep
_LOWER = {i: i + 32 for i in range(65, 91)}   # ASCII-only, like jq ascii_downcase
_UPPER = {i: i - 32 for i in range(97, 123)}  # ASCII-only, like jq ascii_upcase


def fold(s):
    return s.translate(_FOLD)


def pkey(name):
    """Letters-only lowercase full-name key ("Tim Stützle" -> "timstutzle")."""
    return "".join(ch for ch in fold(name).translate(_LOWER) if "a" <= ch <= "z")


def nkey(name):
    """Kalshi code key: first initial + rest of the name, capitals only ("T.J. Oshie" -> "TOSHIE")."""
    parts = fold(name).split(" ")
    s = parts[0][0:1] + "".join(parts[1:])
    return "".join(ch for ch in s.translate(_UPPER) if "A" <= ch <= "Z")


def leg_code_key(ticker, team):
    """Third ticker segment without digits and without the team prefix (stage D join key)."""
    code = "".join(ch for ch in ticker.split("-")[2] if not "0" <= ch <= "9")
    return code[len(team):] if team and code.startswith(team) else code


def parse_player_ticker(ticker, teams=TEAMS):
    """Split a Kalshi NHL player ticker when the team is not given (placed-ticket builder)."""
    s = ticker.split("-")
    mt = s[1][7:]
    cut = next((i for i in (2, 3) if mt[:i] in teams and mt[i:] in teams), None)
    if cut is None:
        return None
    aw, hm = mt[:cut], mt[cut:]
    code = "".join(ch for ch in s[2] if not "0" <= ch <= "9")
    team = hm if code.startswith(hm) and (not code.startswith(aw) or len(hm) > len(aw)) else aw
    return {"series": s[0], "team": team, "opp": aw if team == hm else hm, "key": leg_code_key(ticker, team),
            "rung": _tonum(s[3]), "ok_prefix": code.startswith(team)}


# ----------------------------------------------------------------------------- stage A
def _sec(v):
    if v is None or v == "":
        return 0
    p = v.split(":")
    return _tonum(p[0]) * 60 + _tonum(p[1])


def stage_a(summary):
    """One ESPN NHL summary -> game row, or None when the game is not completed."""
    c = summary["header"]["competitions"][0]
    if ((c.get("status") or {}).get("type") or {}).get("completed") is not True:
        return None
    ts = from_iso(c["date"][0:16] + ":00Z")
    teams = [{"ha": x.get("homeAway"), "ab": (x.get("team") or {}).get("abbreviation"), "sc": _tonum(x.get("score"))}
             for x in c["competitors"]]
    skaters = []
    for tb in summary["boxscore"]["players"]:
        t = tb["team"]["abbreviation"]
        for grp in tb["statistics"]:
            if grp.get("name") == "goalies":
                continue
            keys = grp.get("keys") or []
            for a in grp.get("athletes") or []:
                stats = a.get("stats")
                if stats is None or len(stats) == 0:
                    continue
                s = {k: (stats[i] if i < len(stats) else None) for i, k in enumerate(keys)}
                ath = a.get("athlete") or {}
                skaters.append({"id": ath.get("id"), "nm": ath.get("displayName"),
                                "pos": (ath.get("position") or {}).get("abbreviation"), "t": t,
                                "toi": _sec(s.get("timeOnIce")), "pp": _sec(s.get("powerPlayTimeOnIce")),
                                "sh": _sec(s.get("shortHandedTimeOnIce")), "g": _tonum(s.get("goals")),
                                "a": _tonum(s.get("assists")), "s": _tonum(s.get("shotsTotal"))})
    return {"gid": summary["header"]["id"], "start": c["date"], "ts": ts, "teams": teams, "P": skaters, "d": pt_date(ts)}


# ----------------------------------------------------------------------------- stage B
def team_split(g):
    """Two team blocks of a game, in team-code order; team PP seconds = sum of skater PP seconds / 5."""
    T = [{"t": grp[0].get("t"), "tpp": jadd([p["pp"] for p in grp]) / 5, "pl": grp}
         for grp in group_by(g["P"], lambda p: p.get("t"))]
    if len(T) < 2:
        raise ValueError("game %s does not have two teams" % g.get("gid"))
    return T


class State:
    """Team histories, schedule dates and name indexes built from every row handed in."""

    def __init__(self, rows):
        rows = list(rows)
        self.G = sorted([r for r in rows if "P" in r], key=lambda r: jkey(r.get("ts")))
        self.H, self.SD, self.N, self.NK = {}, {}, {}, {}
        for g in self.G:
            T = team_split(g)
            for i in range(2):
                tm, op = T[i], T[1 - i]
                self.H.setdefault(tm["t"], []).append({
                    "ts": g["ts"], "d": g["d"], "gid": g["gid"], "opp": op["t"], "tpp": tm["tpp"], "tppa": op["tpp"],
                    "pl": [{k: p.get(k) for k in ("id", "nm", "pos", "pp", "toi", "g", "a", "s")} for p in tm["pl"]]})
            for p in g["P"]:
                e = {"t": p.get("t"), "id": p.get("id"), "ts": g["ts"], "pos": p.get("pos"), "nm": p.get("nm")}
                self.N.setdefault(pkey(p["nm"]), []).append(e)
                self.NK.setdefault(nkey(p["nm"]), []).append(e)
        for s in rows:
            if s.get("sch") == 1:
                self.SD.setdefault(s["h"], []).append(s["d"])
                self.SD.setdefault(s["a"], []).append(s["d"])


def _mean(xs):
    return None if len(xs) == 0 else jadd(xs) / len(xs)


def _shr(rows):
    if len(rows) == 0:
        return None
    tp = jadd([r["tpp"] for r in rows])
    return None if tp < 1 else jadd([r["pp"] for r in rows]) / tp


def _sdv(xs):
    n = len(xs)
    if n < 3:
        return None
    m = jadd(xs) / n
    return math.sqrt(jadd([(x - m) * (x - m) for x in xs]) / (n - 1))


def asof_features(st, t, o, pid, asof, d):
    """Features from games that STARTED strictly before `asof` (a game at ts == asof is excluded)."""
    h = [g for g in st.H.get(t, []) if g["ts"] < asof]
    oh = [g for g in st.H.get(o, []) if g["ts"] < asof]
    flat = [p for g in h[-5:] for p in g["pl"]]
    r5 = [{"id": grp[0]["id"], "v": jadd([p["pp"] for p in grp])} for grp in group_by(flat, lambda p: p["id"])]
    r5 = sorted(r5, key=lambda r: 0 - r["v"])  # stable: ties stay in id-string order
    ri = jindex([r["id"] for r in r5], pid)
    ma = [{"pp": r["pp"], "tpp": g["tpp"], "toi": r["toi"], "g": r["g"], "a": r["a"], "s": r["s"], "ts": g["ts"], "d": g["d"]}
          for g in h for r in g["pl"] if r["id"] == pid]
    m10 = ma[-10:]
    hd = [g["d"] for g in h]
    sd = unique([x for x in st.SD.get(t, []) if x < d])
    s10 = sd[-10:]
    last_on_file = hd[-1] if hd else "0000"
    toi_sum = jadd([r["toi"] for r in m10])
    return {
        "nt": len(h), "na": len(ma), "sh10": _shr(m10), "sh3": _shr(ma[-3:]), "shl": _shr(ma[-1:]), "sha": _shr(ma),
        "rk5": 99 if ri is None else ri + 1,
        "unit5": sorted([r["id"] for r in r5[0:5]], key=jkey),
        "d5": len([g for g in h[-5:] if any(p["id"] == pid for p in g["pl"])]),
        "sd10": _sdv([r["pp"] / r["tpp"] for r in m10 if r["tpp"] >= 60]),
        "n45": len([r for r in m10 if r["tpp"] >= 60 and (r["pp"] / r["tpp"]) >= 0.45]),
        "tpp10": _mean([g["tpp"] for g in h[-10:]]), "otppa10": _mean([g["tppa"] for g in oh[-10:]]),
        "pt10": _mean([r["g"] + r["a"] for r in m10]), "g10": _mean([r["g"] for r in m10]),
        "s10": _mean([r["s"] for r in m10]), "toi10": _mean([r["toi"] for r in m10]),
        "ppf10": None if (len(m10) == 0 or toi_sum < 1) else jadd([r["pp"] for r in m10]) / toi_sum,
        "lts": ma[-1]["ts"] if ma else None, "ld": ma[-1]["d"] if ma else None,
        "ltts": h[-1]["ts"] if h else None, "ltd": h[-1]["d"] if h else None,
        "sched10": len(s10), "cov10": len([x for x in s10 if x in hd]),
        "miss_recent": len([x for x in sd if x > last_on_file])}


def _match_target(st, x, ts, nk):
    c1 = [c for c in st.N.get(pkey(x["nm"]), []) if c["ts"] < ts] if x.get("nm") is not None else []
    c2 = [c for c in st.NK.get(nk, []) if c["ts"] < ts]
    c1t = [c for c in c1 if c["t"] == x.get("t")]
    c2t = [c for c in c2 if c["t"] == x.get("t")]
    n2t = len(unique([c["id"] for c in c2t]))
    if len(c1t) > 0:
        return "team", max_by(c1t, lambda c: c["ts"])
    if len(c1) > 0:
        return "other_team", max_by(c1, lambda c: c["ts"])
    if n2t == 1:
        return "team_nk", max_by(c2t, lambda c: c["ts"])
    if n2t > 1:
        return "ambiguous", None
    if x.get("nm") is None and len(unique([c["id"] for c in c2])) == 1:
        return "other_team", max_by(c2, lambda c: c["ts"])
    return "none", None


def stage_b(games, slate_rows):
    """History rows (each with its own strictly-prior features) followed by the target rows."""
    rows_in = list(games) + list(slate_rows)
    st = State(rows_in)
    out = []
    for g in st.G:
        T = team_split(g)
        for i in range(2):
            tm, op = T[i], T[1 - i]
            for p in tm["pl"]:
                for side in g["teams"]:
                    if side.get("ab") != tm["t"]:
                        continue
                    out.append({"gid": g["gid"], "d": g["d"], "ts": g["ts"], "t": tm["t"], "o": op["t"], "ha": side.get("ha"),
                                "id": p["id"], "nm": p["nm"], "k": pkey(p["nm"]), "nk": nkey(p["nm"]), "pos": p.get("pos"),
                                "y": {"pp": p["pp"], "tpp": tm["tpp"], "toi": p["toi"], "g": p["g"], "a": p["a"], "s": p["s"]},
                                "f": asof_features(st, tm["t"], op["t"], p["id"], g["ts"], g["d"])})
    for x in rows_in:
        if x.get("tg") != 1:
            continue
        ts = from_iso(x["start"][0:16] + ":00Z")
        nk = alt(x.get("nk"), None)
        if nk is None:
            nk = nkey(x["nm"])
        mt, m = _match_target(st, x, ts, nk)
        m = m or {}
        name = alt(x.get("nm"), m.get("nm"), None)
        out.append({**x, "ts": ts, "nk": nk, "nm": name, "k": pkey(alt(x.get("nm"), m.get("nm"), "")),
                    "id": alt(m.get("id"), None), "pos": alt(m.get("pos"), None), "mt": mt, "pt": alt(m.get("t"), None),
                    "f": asof_features(st, x.get("t"), x.get("opp"), m["id"], ts, x["d"]) if m else None})
    return out


# ----------------------------------------------------------------------------- stage C
def blend(f):
    if f.get("sh10") is None:
        return None
    return f["sh10"] if f.get("sh3") is None else (f["sh3"] + f["sh10"]) / 2


def share_bin(x):
    return len([e for e in EDGES if e <= x])


def pp_class(f):
    if f["na"] < MIN_PRIOR_GAMES or f.get("sh10") is None:
        return "unknown"
    if f["rk5"] <= 5 and f["sh10"] >= PP1_SHARE:
        return "PP1"
    return "PP2" if f["sh10"] >= PP2_SHARE else "noPP"


def role_change(cls, delta):
    if cls == "unknown" or delta is None:
        return None
    if delta >= ROLE_DELTA:
        return "up"
    return "down" if delta <= (0 - ROLE_DELTA) else "none"


def first_unit_prob(tb, f, min_train=500):
    """P(realised share >= 0.45 tonight) from a table of earlier dates, shrunk with K=20 to the bin rate."""
    if f is None or f["na"] < MIN_PRIOR_GAMES or f.get("sh10") is None or alt((tb or {}).get("n"), 0) < min_train:
        return None
    b = str(share_bin(blend(f)))
    k = ("1" if f["rk5"] <= 5 else "0") + "|" + b
    pb = alt(tb["b"].get(b), [0, 0])
    p0 = (pb[1] + 1) / (pb[0] + 2)
    pc = alt(tb["c"].get(k), [0, 0])
    return (pc[1] + SHRINK_K * p0) / (pc[0] + SHRINK_K)


def _ge(pmf, k):
    return None if pmf is None else 1 - alt(jadd(pmf[0:k]), 0)


def _player_row(b, src, tb, Y, min_train):
    f = b.get("f")
    c = "unknown" if f is None else pp_class(f)
    dl = None if (f is None or f.get("sh10") is None or f.get("shl") is None) else f["shl"] - f["sh10"]
    bl = None if f is None else blend(f)
    p1 = first_unit_prob(tb, f, min_train)
    age = None if (f is None or f.get("lts") is None) else (b["ts"] - f["lts"]) / 86400
    tage = None if (f is None or f.get("ltts") is None) else (b["ts"] - f["ltts"]) / 86400
    na = None if f is None else f["na"]
    if b.get("id") is None:
        status = "AMBIGUOUS_NAME" if b.get("mt") == "ambiguous" else "NO_NAME_MATCH"
    elif na == 0:
        status = "NO_HISTORY"
    elif na is None or na < MIN_PRIOR_GAMES:  # jq: null < 5 is true
        status = "THIN_SAMPLE"
    elif (age is not None and age > 4) or f["miss_recent"] > 0:
        status = "OK_STALE"
    else:
        status = "OK"
    known = c != "unknown"
    flags = []
    if c == "PP1":
        flags.append("PP1")
    if known and f["sh10"] >= STAR_SHARE:
        flags.append("STAR_SHARE")
    if known and dl is not None and dl >= ROLE_DELTA:
        flags.append("ROLE_UP")
    if known and dl is not None and dl <= (0 - ROLE_DELTA):
        flags.append("ROLE_DOWN")
    if known and f.get("sd10") is not None and f["sd10"] >= 0.20:
        flags.append("ROLE_UNSTABLE")
    if p1 is not None and 0.25 <= p1 <= 0.75:
        flags.append("FIRST_UNIT_UNCERTAIN")
    if age is not None and age > 4:
        flags.append("STALE_FEATURE")
    if f is not None and f["miss_recent"] > 0:
        flags.append("TEAM_GAMES_MISSING")
    if f is not None and f["sched10"] >= 10 and f["cov10"] < 5:
        flags.append("LOW_COVERAGE")
    if b.get("mt") == "other_team":
        flags.append("TEAM_CHANGED")
    etp = None if (f is None or f.get("tpp10") is None or f.get("otppa10") is None) else (f["tpp10"] + f["otppa10"]) / 2
    y = Y.get(alt(b.get("eid"), b.get("gid"), "") + "|" + alt(b.get("id"), ""))
    features = None if f is None else {
        "prior_games": f["na"], "team_prior_games": f["nt"], "pp_share_l10": r4(f["sh10"]), "pp_share_l3": r4(f["sh3"]),
        "pp_share_last": r4(f["shl"]), "pp_share_season": r4(f["sha"]), "pp_share_blend": r4(bl), "pp_rank5": f["rk5"],
        "pp_share_sd10": r4(f["sd10"]), "games_ge45_l10": f["n45"], "dressed_l5": f["d5"], "pp_toi_frac_l10": r4(f["ppf10"]),
        "team_pp_sec_l10": r4(f["tpp10"]), "opp_pp_sec_allowed_l10": r4(f["otppa10"]), "exp_team_pp_sec": r4(etp),
        "exp_player_pp_sec": None if (etp is None or bl is None) else r4(etp * bl), "pts_pg_l10": r4(f["pt10"]),
        "goals_pg_l10": r4(f["g10"]), "sog_pg_l10": r4(f["s10"]), "toi_sec_l10": r4(f["toi10"])}
    coverage = None if f is None else {
        "player_last_game": f["ld"], "team_last_game": f["ltd"], "feature_age_days": r4(age), "team_age_days": r4(tage),
        "team_games_missing": f["miss_recent"], "sched10": f["sched10"], "cov10": f["cov10"]}
    if "ROLE_DOWN" in flags:
        yes_floor = "CAUTION"
    elif "STAR_SHARE" in flags and status == "OK":
        yes_floor = "PREFER"
    else:
        yes_floor = "NEUTRAL"
    pmf = b.get("pp")
    prod = None if pmf is None else {
        "points_mean": r4(b.get("pm")), "p_pts_ge1": r4(_ge(pmf, 1)), "p_pts_ge2": r4(_ge(pmf, 2)),
        "p_pts_ge3": r4(_ge(pmf, 3)), "generated_utc": b.get("gen"), "features_asof": b.get("fa")}
    outcome = None if y is None else {
        "pp_sec": y["pp"], "team_pp_sec": y["tpp"], "pp_share": r4(y["pp"] / y["tpp"]) if y["tpp"] >= 1 else None,
        "points": y["g"] + y["a"], "goals": y["g"], "assists": y["a"], "sog": y["s"], "toi_sec": y["toi"]}
    return {
        "schema_version": SCHEMA_PLAYER, "row_type": "player", "source": src, "sport": "nhl", "slate_date": b.get("d"),
        "event_id": alt(b.get("eid"), b.get("gid"), None), "nhl_game_id": alt(b.get("g"), None), "start_utc": to_iso(b["ts"]),
        "team": b.get("t"), "opponent": alt(b.get("opp"), b.get("o")), "home_away": alt(b.get("ha"), None),
        "player_name": b.get("nm"), "player_key": b.get("k"), "kalshi_code_key": b.get("nk"),
        "espn_athlete_id": b.get("id"), "nhl_player_id": alt(b.get("nid"), None), "position": b.get("pos"),
        "match": alt(b.get("mt"), "self"), "status": status, "pp_class": c, "pp_share_delta_last": r4(dl),
        "pp_role_change": role_change(c, dl), "p_first_unit_tonight": r4(p1),
        "p_first_unit_train_n": alt((tb or {}).get("n"), 0),
        "exposure_group": ("nhl:pp1:" + b["d"] + ":" + b["t"]) if c == "PP1" else None,
        "pp1_unit_key": None if (f is None or len(f["unit5"]) == 0) else b["t"] + ":" + "-".join(f["unit5"]),
        "in_unit5": None if f is None else f["rk5"] <= 5, "features": features, "coverage": coverage, "flags": flags,
        "advisory": {"no_ceiling": "CAUTION" if "ROLE_UP" in flags else "NEUTRAL", "yes_floor": yes_floor,
                     "provenance": "LADDER_ONLY_RISK" if c in ("PP1", "PP2") else "OK"},
        "prod": prod, "applies_to": list(APPLIES_TO), "promoted": False, "action": "NONE", "leg_adjust_pp": 0,
        "max_stake_change_usd": 0, "outcome": outcome}


def stage_c(rows, min_train=500):
    """Stage-B rows -> player shadow rows. Each date's first-unit table uses earlier dates only."""
    rows = list(rows)
    train = []
    for r in rows:
        f = r.get("f")
        if "y" in r and f["na"] >= MIN_PRIOR_GAMES and f.get("sh10") is not None and r["y"]["tpp"] >= 120:
            train.append((r["d"], str(share_bin(blend(f))), "1" if f["rk5"] <= 5 else "0",
                          1 if (r["y"]["pp"] / r["y"]["tpp"]) >= PP1_SHARE else 0))
    tables = {}
    for d in unique([r.get("d") for r in rows]):
        if d is None:
            continue
        tb = {"n": 0, "c": {}, "b": {}}
        for rd, b, u, h in train:
            if rd < d:
                tb["n"] += 1
                for tab, key in ((tb["c"], u + "|" + b), (tb["b"], b)):
                    cell = tab.setdefault(key, [0, 0])
                    cell[0] += 1
                    cell[1] += h
        tables[d] = tb
    Y = {r["gid"] + "|" + r["id"]: r["y"] for r in rows if "y" in r}
    out = [_player_row(r, "replay_game", tables.get(r.get("d")), Y, min_train) for r in rows if "y" in r]
    for r in rows:
        if r.get("tg") == 1:
            src = {"leg": "replay_leg", "plc": "replay_placed"}.get(r.get("src"), "slate_forecast")
            out.append(_player_row(r, src, tables.get(r.get("d")), Y, min_train))
    return out


# ----------------------------------------------------------------------------- stage D
def stage_d(shadow_rows, leg_rows):
    """Join leg quotes to player shadow rows on slate date + team + Kalshi code key. Tags only."""
    S = {}
    for r in shadow_rows:
        if r.get("row_type") != "player":
            continue
        k = r["slate_date"] + "|" + r["team"] + "|" + alt(r.get("kalshi_code_key"), "")
        pri = SOURCE_PRI.get(r.get("source"))
        cur = S.get(k) or {"pri": 0, "ids": [], "row": None, "o": None}
        take = pri is not None and pri >= cur["pri"]
        S[k] = {"pri": pri if take else cur["pri"], "ids": unique(cur["ids"] + [r.get("espn_athlete_id")]),
                "row": r if take else cur["row"], "o": alt(cur["o"], r.get("outcome"))}
    out = []
    for l in leg_rows:
        if "ticker" not in l or "src" not in l:
            continue
        series = l["ticker"].split("-")[0]
        stat = SERIES_STAT.get(series)
        nk = leg_code_key(l["ticker"], l.get("team"))
        e = S.get(l["slate_date"] + "|" + l["team"] + "|" + nk)
        if e is None or len([i for i in e["ids"] if i is not None]) > 1:
            p = None
        else:
            p = e["row"]
        o = None if p is None else alt(p.get("outcome"), e["o"])
        if o is None or stat is None:
            box = None
        elif l.get("side") == "yes":
            box = 1 if o[stat] >= l["rung"] else 0
        else:
            box = 1 if o[stat] < l["rung"] else 0
        res = l["result"] if l.get("result") is not None else box
        prot = "PROT" in l["ticker"]
        w = r3(l["ask"] - l["bid"]) if (l.get("ask") is not None and l.get("bid") is not None) else None
        P = p or {}
        pf = alt(P.get("flags"), [])
        side, cls = l.get("side"), P.get("pp_class")
        tags = []
        if side == "no" and cls == "PP1":
            tags.append("NO_ON_PP1")
        if side == "no" and "ROLE_UP" in pf:
            tags.append("NO_ROLE_UP")
        if side == "no" and "ROLE_DOWN" in pf:
            tags.append("NO_ROLE_DOWN")
        if side == "yes" and "STAR_SHARE" in pf:
            tags.append("YES_STAR_SHARE")
        if side == "yes" and "ROLE_DOWN" in pf:
            tags.append("YES_ROLE_DOWN")
        if side == "yes" and not prot:
            tags.append("YES_NOT_PROT")
        if "FIRST_UNIT_UNCERTAIN" in pf:
            tags.append("FIRST_UNIT_UNCERTAIN")
        if "STALE_FEATURE" in pf or "TEAM_GAMES_MISSING" in pf:
            tags.append("STALE_FEATURE")
        if w is not None and w >= 0.05:
            tags.append("WIDE_QUOTE")
        adv = []
        if p is not None and cls in ("PP1", "PP2"):
            adv.append("CHECK_PROB_SOURCE_HAS_PP_INPUT")
        if alt(P.get("exposure_group"), None) is not None:
            adv.append("COUNT_AS_ONE_EXPOSURE")
        if side == "yes" and not prot:
            adv.append("YES_PLAYER_PROP_REQUIRES_PROT")
        if side == "no" and "ROLE_UP" in pf:
            adv.append("SHADOW_CAUTION_ROLE_UP")
        feats, cov = P.get("features") or {}, P.get("coverage") or {}
        tip = l.get("tip")
        out.append({
            "schema_version": SCHEMA_LEG, "sport": "nhl", "src": l.get("src"), "slate_date": l.get("slate_date"),
            "ticker": l["ticker"], "leg": l.get("leg"), "series": series, "side": side, "rung": l.get("rung"), "stat": stat,
            "is_prot": prot, "team": l.get("team"), "kalshi_code_key": nk, "player_name": alt(P.get("player_name"), None),
            "event_id": alt(P.get("event_id"), None), "tip_local": tip, "quote_logged_at": l.get("logged_at"),
            "quote_before_start": None if tip is None else jkey(l.get("logged_at")) < jkey(tip),
            "ask": l.get("ask"), "bid": l.get("bid"), "mid": l.get("mid"), "width": w, "cal_p": l.get("cal_p"),
            "model_p": l.get("model_p"), "joined": p is not None,
            "join_status": "NO_SHADOW_ROW" if e is None else ("AMBIGUOUS" if p is None else "OK"),
            "status": alt(P.get("status"), "NO_SHADOW_ROW"), "pp_class": alt(cls, "unknown"),
            "pp_role_change": alt(P.get("pp_role_change"), None), "pp_share_l10": alt(feats.get("pp_share_l10"), None),
            "pp_share_last": alt(feats.get("pp_share_last"), None),
            "pp_share_delta_last": alt(P.get("pp_share_delta_last"), None),
            "p_first_unit_tonight": alt(P.get("p_first_unit_tonight"), None),
            "exposure_group": alt(P.get("exposure_group"), None), "pp1_unit_key": alt(P.get("pp1_unit_key"), None),
            "feature_age_days": alt(cov.get("feature_age_days"), None),
            "team_games_missing": alt(cov.get("team_games_missing"), None), "player_flags": pf, "leg_tags": tags,
            "advisory_codes": adv, "flag_applies": False, "promoted": False, "action": "NONE",
            "gate_decision_changed": False, "leg_adjust_pp": 0, "max_stake_change_usd": 0, "result": res,
            "result_source": "ledger" if l.get("result") is not None else ("espn_box" if res is not None else None),
            "box_result": box, "outcome_stat": None if (o is None or stat is None) else o[stat],
            "outcome_pp_share": alt((o or {}).get("pp_share"), None),
            "outcome_team_pp_sec": alt((o or {}).get("team_pp_sec"), None)})
    return out


# ----------------------------------------------------------------------------- stage E
def _slip_leg_key(x):
    if x.get("leg") is not None:
        return x["leg"]
    return json.dumps([x.get("event_id"), x.get("player_key"), x.get("stat"), x.get("line"), x.get("side")],
                      separators=(",", ":"), ensure_ascii=False)


def stage_e(leg_shadow_rows, player_shadow_rows, slip_rows):
    """Slip audit: one row per Kalshi ticket or Dabble slip. Counts same-PP1-unit exposure; no action."""
    LS, PS = {}, {}
    for r in list(leg_shadow_rows) + list(player_shadow_rows):
        if r.get("schema_version") == SCHEMA_LEG:
            LS[r["leg"]] = r
        elif (r.get("schema_version") == SCHEMA_PLAYER and r.get("event_id") is not None
              and r.get("source") != "replay_placed"):
            PS[r["event_id"] + "|" + r["player_key"]] = r
    out = []
    for grp in group_by([r for r in slip_rows if "slip_id" in r], lambda r: r["slip_id"]):
        L = unique_by(grp, _slip_leg_key)
        E = []
        for x in L:
            ls = LS.get(x["leg"]) if x.get("leg") is not None else None
            ps = None
            if ls is None and x.get("event_id") is not None and x.get("player_key") is not None:
                ps = PS.get(x["event_id"] + "|" + x["player_key"])
            a, b = ls or {}, ps or {}
            E.append({"x": x, "cls": alt(a.get("pp_class"), b.get("pp_class"), None),
                      "grp": alt(a.get("exposure_group"), b.get("exposure_group"), None),
                      "nm": alt(a.get("player_name"), b.get("player_name"), None),
                      "pid": alt(a.get("kalshi_code_key"), b.get("player_key"), None),
                      "tags": alt(a.get("leg_tags"), []),
                      "joined": bool((ls is not None and ls.get("joined")) or ps is not None),
                      "yes_np": bool(x.get("sport") == "nhl" and x.get("side") == "yes" and ls is not None
                                     and not ls.get("is_prot")),
                      "miss": x.get("result") == "miss" or (x.get("result") == 0 and x.get("result") is not False)})
        G = []
        for gg in group_by([e for e in E if e["grp"] is not None], lambda e: e["grp"]):
            G.append({"exposure_group": gg[0]["grp"], "n_legs": len(gg), "players": unique([e["nm"] for e in gg]),
                      "n_players": len(unique([e["pid"] for e in gg])), "n_missed": len([e for e in gg if e["miss"]]),
                      "n_players_missed": len(unique([e["pid"] for e in gg if e["miss"]]))})
        pairs = alt(jadd([g["n_players"] * (g["n_players"] - 1) / 2 for g in G]), 0)
        ynp = len([e for e in E if e["yes_np"]])
        rup = len([e for e in E if "NO_ROLE_UP" in e["tags"]])
        first = L[0]
        kind = first.get("kind")
        decl = alt(first.get("size"), first.get("ticket_n_legs"), None)
        is16 = alt(decl, len(L)) == 16
        adv = []
        if pairs > 0:
            adv.append("SAME_PP1_UNIT_PAIR")
        if ynp > 0:
            adv.append("YES_PLAYER_PROP_REQUIRES_PROT")
        if rup > 0:
            adv.append("SHADOW_CAUTION_ROLE_UP")
        if kind == "dabble16" and not is16:
            adv.append("DABBLE_SLIP_NOT_16")
        ask_product = None
        if kind == "kalshi_combo":
            acc = 1
            for x in L:
                acc = acc * alt(x.get("ask"), 1)
            ask_product = r4(acc)
        out.append({
            "schema_version": SCHEMA_SLIP, "slip_id": first.get("slip_id"), "kind": kind,
            "slate_date": min_by([x.get("slate_date") for x in L], lambda v: v), "n_legs": len(L), "declared_size": decl,
            "n_nhl_legs": len([x for x in L if x.get("sport") == "nhl"]), "n_joined": len([e for e in E if e["joined"]]),
            "n_pp1_legs": len([e for e in E if e["cls"] == "PP1"]), "groups": G, "same_unit_pairs": pairs,
            "max_unit_players": alt(max_by([g["n_players"] for g in G], lambda v: v), 0),
            "effective_exposures": len(L) - alt(jadd([g["n_legs"] - 1 for g in G]), 0), "yes_without_prot": ynp,
            "role_up_no_legs": rup, "dabble_16_ok": is16 if kind == "dabble16" else None, "advisories": adv,
            "replacement_rule": REPLACEMENT_RULE, "action": "NONE", "promoted": False, "max_stake_change_usd": 0,
            "n_missed": len([e for e in E if e["miss"]]), "ask_product": ask_product,
            "ticket_won": first.get("ticket_won"), "ticket_pnl_usd": first.get("ticket_pnl")})
    return out


# ----------------------------------------------------------------------------- stage F
def stage_f(leg_shadow_rows, exclude_src=("trk_dec27",)):
    """Post-mortem tags for graded legs. Uses the realised share on purpose; never a pre-bet input."""
    out = []
    for l in leg_shadow_rows:
        if l.get("result") is None or l.get("src") in exclude_src:
            continue
        dd = None
        if l.get("outcome_pp_share") is not None and l.get("pp_share_l10") is not None and l.get("pp_class") != "unknown":
            dd = r4(l["outcome_pp_share"] - l["pp_share_l10"])
        tps, lt, side = l.get("outcome_team_pp_sec"), l.get("leg_tags") or [], l.get("side")
        t = []
        if l.get("outcome_stat") is None:
            t.append("NO_BOX")
        if dd is not None and dd >= ROLE_DELTA:
            t.append("DEPLOY_UP")
        if dd is not None and dd <= (0 - ROLE_DELTA):
            t.append("DEPLOY_DOWN")
        if tps is not None and tps >= 460:
            t.append("TEAM_PP_HEAVY")
        if tps is not None and tps <= 120:
            t.append("TEAM_PP_LIGHT")
        for pre, tag in (("NO_ROLE_UP", "PRE_ROLE_UP"), ("NO_ROLE_DOWN", "PRE_ROLE_DOWN"),
                         ("FIRST_UNIT_UNCERTAIN", "PRE_FIRST_UNIT_UNCERTAIN"), ("STALE_FEATURE", "PRE_STALE_FEATURE")):
            if pre in lt:
                t.append(tag)
        if l["result"] == 1:
            mc = None
        elif "NO_BOX" in t:
            mc = "NO_BOX"
        elif (side == "no" and "DEPLOY_UP" in t) or (side == "yes" and "DEPLOY_DOWN" in t):
            mc = "DEPLOYMENT_SURPRISE"
        elif (side == "no" and "TEAM_PP_HEAVY" in t) or (side == "yes" and "TEAM_PP_LIGHT" in t):
            mc = "PP_VOLUME"
        else:
            mc = "ORDINARY"
        row = {"schema_version": SCHEMA_PM}
        for k in ("src", "slate_date", "ticker", "leg", "series", "side", "rung", "ask", "mid", "result", "player_name",
                  "team", "pp_class", "pp_role_change", "pp_share_l10", "p_first_unit_tonight"):
            row[k] = l.get(k)
        row.update({"realized_pp_share": l.get("outcome_pp_share"), "deploy_delta": dd, "realized_team_pp_sec": tps,
                    "outcome_stat": l.get("outcome_stat"), "exposure_group": l.get("exposure_group"), "pm_tags": t,
                    "miss_class": mc, "action": "NONE"})
        out.append(row)
    return out


# ----------------------------------------------------------------------------- validators, read side
PLAYER_KEYS = ("schema_version", "row_type", "source", "sport", "slate_date", "event_id", "start_utc", "team", "opponent",
               "player_name", "player_key", "kalshi_code_key", "espn_athlete_id", "status", "pp_class", "pp_role_change",
               "p_first_unit_tonight", "exposure_group", "pp1_unit_key", "features", "coverage", "flags", "advisory",
               "applies_to", "promoted", "action", "leg_adjust_pp", "max_stake_change_usd", "outcome")
LEG_KEYS = ("schema_version", "ticker", "leg", "series", "side", "rung", "is_prot", "team", "kalshi_code_key", "ask",
            "joined", "join_status", "status", "pp_class", "exposure_group", "player_flags", "leg_tags", "advisory_codes",
            "flag_applies", "promoted", "action", "gate_decision_changed", "leg_adjust_pp", "max_stake_change_usd", "result")


def _inert(row):
    bad = []
    if row.get("promoted") is not False:
        bad.append("promoted must be false")
    if row.get("action") != "NONE":
        bad.append("action must be NONE")
    for k in ("leg_adjust_pp", "max_stake_change_usd"):
        if isinstance(row.get(k), bool) or row.get(k) != 0:
            bad.append(k + " must be 0")
    return bad


def validate_player_row(row):
    """List of problems (empty = valid). Includes the look-ahead guard on the newest input game."""
    bad = ["missing key " + k for k in PLAYER_KEYS if k not in row]
    if row.get("schema_version") != SCHEMA_PLAYER:
        bad.append("wrong schema_version")
    bad += _inert(row)
    cov = row.get("coverage")
    if cov and cov.get("player_last_game") is not None:
        age = cov.get("feature_age_days")
        if not (cov["player_last_game"] < row.get("slate_date", "") or (age is not None and age > 0)):
            bad.append("look-ahead: newest input game is not before the slate")
    return bad


def validate_leg_row(row):
    bad = ["missing key " + k for k in LEG_KEYS if k not in row]
    if row.get("schema_version") != SCHEMA_LEG:
        bad.append("wrong schema_version")
    bad += _inert(row)
    for k in ("flag_applies", "gate_decision_changed"):
        if row.get(k) is not False:
            bad.append(k + " must be false")
    return bad


def load_shadow(path):
    """Player shadow rows keyed by (slate_date, team, kalshi_code_key); later rows win."""
    return {(r.get("slate_date"), r.get("team"), r.get("kalshi_code_key")): r
            for r in read_jsonl(path) if r.get("row_type") == "player"}


def exposure_groups(leg_rows):
    """exposure_group -> sorted player names; every group counts as ONE exposure."""
    groups = {}
    for r in leg_rows:
        g = r.get("exposure_group")
        if g is not None:
            groups.setdefault(g, set()).add(r.get("player_name") or r.get("kalshi_code_key") or "")
    return {g: sorted(v) for g, v in groups.items()}


def pick_replacement(candidates, used_groups):
    """Standing rule: at an exposure cap switch to a DIFFERENT player (never a tighter rung).
    Returns the first candidate whose exposure_group is None or not already used, else None."""
    used = set(used_groups)
    for c in candidates:
        g = c.get("exposure_group")
        if g is None or g not in used:
            return c
    return None


# ----------------------------------------------------------------------------- I/O, selftest, CLI
def read_jsonl(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def load_json_stream(path):
    """One JSON value, several concatenated values, or an array of values."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    dec, out, i, n = json.JSONDecoder(), [], 0, len(text)
    while True:
        while i < n and text[i].isspace():
            i += 1
        if i >= n:
            return out
        val, i = dec.raw_decode(text, i)
        if isinstance(val, list):
            out.extend(val)
        else:
            out.append(val)


def _norm(v):
    if isinstance(v, float) and math.isfinite(v) and abs(v) < 1e15 and v == int(v):
        return int(v)  # jq prints integral doubles without ".0"
    if isinstance(v, dict):
        return {k: _norm(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_norm(x) for x in v]
    return v


def dumps(row):
    return json.dumps(_norm(row), separators=(",", ":"), ensure_ascii=False)


def diff(a, b, path="$", tol=1e-9):
    """None when equal (numbers within tol), else a message naming the first difference."""
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return None if a is b else "%s: %r != %r" % (path, a, b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return None if abs(a - b) <= tol * max(1.0, abs(a), abs(b)) else "%s: %r != %r" % (path, a, b)
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return "%s: keys differ %r" % (path, sorted(set(a) ^ set(b)))
        for k in a:
            d = diff(a[k], b[k], path + "." + k, tol)
            if d:
                return d
        return None
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return "%s: length %d != %d" % (path, len(a), len(b))
        for i, (x, y) in enumerate(zip(a, b)):
            d = diff(x, y, "%s[%d]" % (path, i), tol)
            if d:
                return d
        return None
    return None if a == b else "%s: %r != %r" % (path, a, b)


_ROW_ID = {"a": ("gid",), "b": ("tg", "src", "gid", "eid", "d", "t", "id", "nk"),
           "c": ("source", "slate_date", "team", "espn_athlete_id", "kalshi_code_key", "event_id"),
           "d": ("src", "leg"), "e": ("slip_id",), "f": ("src", "leg")}


def compare_rows(stage, got, want):
    """Positional when the lengths match; otherwise every golden row must equal the computed row with its key."""
    if len(got) == len(want):
        for i, (g, w) in enumerate(zip(got, want)):
            d = diff(g, w, "stage_%s[%d]" % (stage, i))
            if d:
                return d
        return None
    ident = lambda r: json.dumps([r.get(k) for k in _ROW_ID[stage]])
    index = {ident(r): r for r in got}
    for i, w in enumerate(want):
        g = index.get(ident(w))
        if g is None:
            return "stage_%s: golden row %d has no computed row (%d computed, %d golden)" % (stage, i, len(got), len(want))
        d = diff(g, w, "stage_%s[golden %d]" % (stage, i))
        if d:
            return d
    return None


def run_fixture_stage(stage, d, min_train=20):
    j = lambda name: os.path.join(d, name)
    if stage == "a":
        return [r for r in (stage_a(s) for s in load_json_stream(j("fixture_espn_summary.json"))) if r is not None]
    if stage == "b":
        return stage_b(read_jsonl(j("fixture_games.jsonl")), read_jsonl(j("fixture_slate_inputs.jsonl")))
    if stage == "c":
        return stage_c(read_jsonl(j("out_stage_b.jsonl")), min_train=min_train)
    if stage == "d":
        return stage_d(read_jsonl(j("out_stage_c.jsonl")), read_jsonl(j("fixture_leg_in.jsonl")))
    if stage == "e":
        return stage_e(read_jsonl(j("out_stage_d.jsonl")), read_jsonl(j("out_stage_c.jsonl")), read_jsonl(j("fixture_slip_in.jsonl")))
    return stage_f(read_jsonl(j("out_stage_d.jsonl")))


def selftest(d):
    if not os.path.isdir(d):
        d = os.path.join(os.path.dirname(os.path.abspath(__file__)), d)
    problems = []
    for stage in "abcdef":
        try:
            got = [json.loads(dumps(r)) for r in run_fixture_stage(stage, d)]
            want = read_jsonl(os.path.join(d, "out_stage_%s.jsonl" % stage))
        except OSError as exc:
            problems.append("stage_%s: %s" % (stage, exc))
            continue
        msg = compare_rows(stage, got, want)
        if msg:
            problems.append(msg)
        if stage == "c":
            problems += ["stage_c validate: " + b for r in got for b in validate_player_row(r)][:3]
        if stage == "d":
            problems += ["stage_d validate: " + b for r in got for b in validate_leg_row(r)][:3]
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-242 PP1 time-on-ice share shadow prototype (read-only, no actions).")
    ap.add_argument("--selftest", metavar="DIR", help="run all stages on DIR fixtures and compare with the jq goldens")
    ap.add_argument("--min-train", type=int, default=500, help="stage-c: earlier training rows needed for the table")
    ap.add_argument("stage", nargs="?", choices=["stage-a", "stage-b", "stage-c", "stage-d", "stage-e", "stage-f"])
    ap.add_argument("paths", nargs="*", help="input files in the order given in the README")
    a = ap.parse_args(argv)
    if a.selftest:
        problems = selftest(a.selftest)
        print("selftest ok" if not problems else "selftest FAILED: " + problems[0])
        return 0 if not problems else 1
    if a.stage is None or not a.paths:
        ap.error("give --selftest DIR or a stage with its input paths")
    p = a.paths
    rest = lambda: [r for path in p[1:] for r in read_jsonl(path)]
    if a.stage == "stage-a":
        rows = [r for path in p for r in (stage_a(s) for s in load_json_stream(path)) if r is not None]
    elif a.stage == "stage-b":
        rows = stage_b(read_jsonl(p[0]), rest())
    elif a.stage == "stage-c":
        rows = stage_c([r for path in p for r in read_jsonl(path)], min_train=a.min_train)
    elif a.stage == "stage-d":
        rows = stage_d(read_jsonl(p[0]), rest())
    elif a.stage == "stage-e":
        if len(p) < 3:
            ap.error("stage-e needs: leg shadow rows, player shadow rows, slip rows")
        rows = stage_e(read_jsonl(p[0]), read_jsonl(p[1]), [r for path in p[2:] for r in read_jsonl(path)])
    else:
        rows = stage_f([r for path in p for r in read_jsonl(path)])
    for r in rows:
        sys.stdout.write(dumps(r) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
