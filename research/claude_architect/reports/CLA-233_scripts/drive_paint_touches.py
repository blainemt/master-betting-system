#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CLA-233 prototype: drives and paint touches (catalog item NBA-06), shadow feed.

STATUS -- READ FIRST
    Written 2026-12-27 as a line-for-line port of the three jq programs (stage A,
    stage B, stage C) that were run inline in the research session and saved beside
    this file.  THIS FILE HAS NEVER BEEN EXECUTED: python3 is refused in that runner.
    Before relying on it run

        python3 drive_paint_touches.py --selftest
        python3 -m unittest test_drive_paint_touches -v

    Both compare this port with the jq outputs stored in tests/out_stage_*.jsonl.

WHAT IT DOES
    stage_a(summary)   ESPN game summary -> one row per player with minutes: box line
                       plus play-by-play twins (shot-ending drives, paint attempts,
                       rim attempts, shooting-foul trips drawn, assists on paint makes)
                       and the two teams' totals.
    stage_b(rows)      history rows + target rows -> strictly prior ("as-of") features.
                       A row on slate S sees slates < S only; targets never update state.
    stage_c(asof)      target rows -> shadow rows, schema cla233.nba06.v1.  Log only:
                       promoted=false, action=NONE, 0.0 pp, 0.0 dollars on every row.

    The true NBA tracking statistics (drives, paint touches) are not on disk.  The
    features are play-by-play twins.  load_exact_tier / apply_exact_tier define the
    contract for the real fields once a daily snapshot exists.

SAFETY
    Research only.  Reads JSON, writes one JSONL file under
    research/claude_architect/reports/.  Never opens a database (no sqlite3 import,
    and any input path ending in .db, -wal or -shm is refused).  Places no bet,
    creates no RFQ, edits no production file.  Scope: NBA only.
"""

import argparse
import copy
import datetime as _dt
import glob
import json
import math
import os
import re
import sys

SCHEMA_VERSION = "cla233.nba06.v1"

# Note on jq `//`: `false // null` is null.  Stage B therefore passes
# tgx.pos_known through unchanged (jq `pos_known: $r.pos_known`), so a target
# with pos_known=false keeps False and stage C raises POS_DEFAULTED.  An earlier
# draft used `($r.pos_known // null)`, which silently dropped the flag.

# ---- stage A constants (ESPN half-court feet) --------------------------------
LANE_X_MIN, LANE_X_MAX = 17, 33
LANE_Y_MIN, LANE_Y_MAX = -6, 14
HOOP_X, HOOP_Y = 25, 1.5
RIM_R2 = 20.25                      # 4.5 ft squared, inclusive
NO_COORD = -99                      # stands in for a missing coordinate

COUNT_KEYS = ("drv", "drvm", "pfa", "pfm", "ra", "ram", "apa", "sft", "sftp2", "trips")

# ---- stage B constants -------------------------------------------------------
SHRINK_MIN = 100                    # minutes of league-rate prior on per-36 rates
SHRINK_DFR = 30
SHRINK_PPD = 20
PSHARE_NUM, PSHARE_DEN = 9.4, 20
TEAM_GAME_MIN = 240                 # league minutes = team-games * 240
OPP_MIN_GAMES = 5
OPP_SHRINK_GAMES = 5
WINDOW_GAMES = 10
L5_GAMES = 5

# ---- stage C constants -------------------------------------------------------
MIN_GAMES_OK = 5
STALE_DAYS = 3
CUT_DRIVE = (1.94, 3.08)            # frozen in CLA-143 on rows dated before 2026-12-03
CUT_PAINT = (5.99, 8.34)
CUT_FOULDRAW = (1.17, 1.75)
OPP_PAINT_OPEN_CUT = 0.0262         # frozen here on rows dated before 2026-12-03
OPP_PAINT_SHUT_CUT = -0.0214

PLAYER_FLAGS = ("DRIVER_HI", "DRIVER_LO", "PAINT_HI", "PAINT_LO",
                "FOULDRAW_HI", "FOULDRAW_LO", "S1_NO_CEILING_WATCH")
OTHER_FLAGS = ("OPP_PAINT_OPEN", "OPP_PAINT_SHUT", "STALE_PLAYER_WINDOW",
               "STALE_OPP_WINDOW", "TEAM_CHANGED", "POS_DEFAULTED", "LISTED_OUT")
KNOWN_FLAGS = PLAYER_FLAGS + OTHER_FLAGS

TOP_KEYS = (
    "schema_version", "generated_at_utc", "sport", "slate_date", "espn_event_id",
    "tip_utc", "team", "opponent", "home_away", "kalshi_teams", "player_id",
    "player_name", "player_key", "kalshi_player_prefix", "position", "tier",
    "status", "asof_last_player_slate", "asof_last_opp_slate",
    "days_since_player_game", "days_since_opp_game", "games_prior",
    "minutes_prior", "features", "terciles", "context", "flags", "applies_to",
    "promoted", "action", "leg_adjust_pp", "max_stake_change_usd", "notes",
)
EXACT_KEYS = ("drives_per36_exact", "paint_touches_per36_exact",
              "drive_foul_pct_exact", "pts_per_drive_exact")
FEATURE_KEYS = (
    "drive36", "paint36", "sfd36", "rim36", "apa36", "dfr", "ppd", "pshare",
    "drive36_l10", "paint36_l10", "sfd36_l10", "score_mean_ctrl",
    "lg_drive36", "lg_paint36", "lg_sfd36",
    "opp_paint_allow", "opp_drive_allow", "opp_sfoul_allow", "opp_paint_fg_allow",
    "opp_games_prior", "n_drive_shots_prior", "n_paint_touch_prior",
    "n_sfoul_trips_prior",
) + EXACT_KEYS
TERCILE_KEYS = ("drive", "paint", "fouldraw")
CONTEXT_KEYS = ("injury_status", "projected_minutes", "forecast_generated")
TIERS = ("pbp_twin", "tracking_exact", "none")
STATUSES = ("NO_HISTORY", "THIN_SAMPLE", "OK_STALE", "OK")

APPLIES_TO = (
    "KXNBAPTS", "KXNBAPTSPROT", "KXNBAAST", "KXNBAASTPROT", "KXNBAREB",
    "KXNBAREBPROT", "KXNBA3PT", "KXNBAPRA",
    "dabble:player_points", "dabble:player_points_alternate",
    "dabble:player_assists", "dabble:player_assists_alternate",
    "dabble:player_points_rebounds_assists", "dabble:player_points_assists",
    "dabble:player_points_rebounds",
)
NOTES = ("shadow only; play-by-play twin (shot-ending drives, paint shots plus paint "
         "shooting fouls), not NBA tracking; no leg, rung, price or stake may change "
         "on this row")

_FORBIDDEN_SUFFIXES = (".db", "-wal", "-shm", ".sqlite", ".sqlite3")
_REPORTS_MARKER = os.path.join("research", "claude_architect", "reports") + os.sep

_RE_FT_FIRST = re.compile(r"Free Throw - 1 of")
_RE_FT_COUNT = re.compile(r"1 of ([0-9])")
_RE_ASSIST = re.compile(r"assists\)")
_RE_NUMBER = re.compile(r"^-?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][-+]?[0-9]+)?$")


# ==============================================================================
# jq-semantics helpers
# ==============================================================================

def _alt(x, default):
    """jq `x // default`: default when x is null or false; 0 and "" are kept."""
    return default if (x is None or x is False) else x


def _get(obj, *path):
    """jq-style null-propagating path lookup: _get(e, "a", 0, "b") is `.a[0].b`."""
    cur = obj
    for k in path:
        if cur is None:
            return None
        if isinstance(k, int):
            if not isinstance(cur, list) or k >= len(cur) or k < -len(cur):
                return None
            cur = cur[k]
        else:
            if not isinstance(cur, dict):
                return None
            cur = cur.get(k)
    return cur


def _round_half_away(v):
    """C round(): half away from zero (what jq `round` does).  Python's built-in
    round() is banker's rounding and must not be used here."""
    a = abs(v)
    fl = math.floor(a)
    if a - fl >= 0.5:
        fl += 1
    return -fl if v < 0 else fl


def r4(x):
    """jq `(. * 10000 | round / 10000)`, null-safe."""
    if x is None:
        return None
    q = _round_half_away(x * 10000) / 10000
    if math.isfinite(q) and q == int(q):
        return int(q)
    return q


def _tonumber(v):
    """jq `tonumber`; raises ValueError where jq would raise."""
    if isinstance(v, bool):
        raise ValueError("not a number")
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, str) and _RE_NUMBER.match(v):
        f = float(v)
        if f.is_integer() and abs(f) < 1e15:
            return int(f)
        return f
    raise ValueError("not a number")


def _stat(stats, i):
    """jq `.stats[$i] | tonumber? // 0`."""
    if i is None or i >= len(stats):
        return 0
    try:
        return _alt(_tonumber(stats[i]), 0)
    except ValueError:
        return 0


def _stat_part(stats, i, k):
    """jq `.stats[$i] | split("-")[k] | tonumber? // 0` (0 when anything is missing)."""
    if i is None or i >= len(stats) or not isinstance(stats[i], str):
        return 0
    parts = stats[i].split("-")
    if k >= len(parts):
        return 0
    try:
        return _alt(_tonumber(parts[k]), 0)
    except ValueError:
        return 0


def slate_of(tip_utc):
    """Slate date = calendar date of (tip in UTC minus 10 hours)."""
    t = _dt.datetime.strptime(tip_utc[0:16], "%Y-%m-%dT%H:%M")
    return (t - _dt.timedelta(seconds=36000)).strftime("%Y-%m-%d")


def days_between(a, b):
    """Whole days from date string b to date string a; None if either is None."""
    if a is None or b is None:
        return None
    da = _dt.date(int(a[0:4]), int(a[5:7]), int(a[8:10]))
    db = _dt.date(int(b[0:4]), int(b[5:7]), int(b[8:10]))
    return (da - db).days


# ==============================================================================
# name / join-key helpers (stage C)
# ==============================================================================

_KT = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "NO": "NOP", "WSH": "WAS"}
_SUFFIXES = ("jr", "sr", "ii", "iii", "iv")


def kalshi_team(code):
    """ESPN team code -> Kalshi team code (jq `kt`)."""
    return _alt(_KT.get(code), code)


def _ascii_downcase(s):
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


def _ascii_upcase(s):
    return "".join(chr(ord(c) - 32) if "a" <= c <= "z" else c for c in s)


def _clean(name):
    """Drop apostrophes (code 39 and 8217) and periods (46), then ASCII lower case."""
    return _ascii_downcase("".join(c for c in name if ord(c) not in (39, 8217, 46)))


def _sfx(tokens):
    return [t for t in tokens if len(t) > 0 and t not in _SUFFIXES]


def player_key(name):
    """Lower case, no apostrophes or periods, hyphen to space, generational suffix
    dropped.  Accents are not stripped."""
    return " ".join(_sfx(_clean(name).replace("-", " ").split(" ")))


def kalshi_player_prefix(name, team):
    """Kalshi team code + first initial of the first token + remaining tokens joined,
    upper case, A-Z only.  A hyphen inside a token is not a split point, so
    Karl-Anthony Towns on NY is NYKKTOWNS.  The ticker's player segment is this
    prefix followed by a jersey number or a one/two letter position code."""
    k = _sfx(_clean(name).split(" "))
    first = k[0][0:1] if k else ""
    body = _ascii_upcase(first + "".join(k[1:]))
    return (kalshi_team(team) or "") + re.sub("[^A-Z]", "", body)


# ==============================================================================
# Stage A: ESPN summary -> player-game rows
# ==============================================================================

def inpa(x, y):
    """Inside the lane box (baseline to free-throw line), bounds inclusive."""
    return (x >= LANE_X_MIN) and (x <= LANE_X_MAX) and (y >= LANE_Y_MIN) and (y <= LANE_Y_MAX)


def _z9():
    return {k: 0 for k in COUNT_KEYS}


def _bump(c, dr, m, pa, ra):
    if dr:
        c["drv"] += 1
    if dr and m:
        c["drvm"] += 1
    if pa:
        c["pfa"] += 1
    if pa and m:
        c["pfm"] += 1
    if ra:
        c["ra"] += 1
    if ra and m:
        c["ram"] += 1


def _trip(c, sf, pa, n):
    c["trips"] += 1
    if sf:
        c["sft"] += 1
    if sf and pa and n >= 2:
        c["sftp2"] += 1


def stage_a(summary):
    """One row per player with minutes > 0 in a completed game.

    Twin rules (ESPN play-by-play):
      drive attempt        shot whose type text contains "Driving"
      paint attempt        two-pointer inside the lane box
      rim attempt          two-pointer within 4.5 ft of the hoop at (25, 1.5)
      shooting-foul trip   a "Shooting Foul" play names only the fouler, so the trip
                           is credited to the shooter of the next "Free Throw - 1 of N"
      sftp2                such a trip where the foul was in the lane box and N >= 2
                           (a fouled miss: no field-goal attempt was recorded)
      apa                  assist on a paint make
    """
    s = summary
    g = _get(s, "header", "id")
    cmp_ = _get(s, "header", "competitions", 0)
    dt = _get(cmp_, "date")
    if _alt(_get(cmp_, "status", "type", "completed"), False) is not True:
        return []
    slate = slate_of(dt)
    home_away = {}
    abbr_of = {}
    for x in (_get(cmp_, "competitors") or []):
        home_away[_get(x, "team", "abbreviation")] = _get(x, "homeAway")
        abbr_of[_get(x, "team", "id")] = _get(x, "team", "abbreviation")

    pend = None          # set by a Shooting Foul, consumed by the next first free throw
    pl = {}              # athlete id -> counts
    tm = {}              # team abbreviation -> counts
    for e in _alt(_get(s, "plays"), []):
        tt = _alt(_get(e, "type", "text"), "")
        pid0 = _get(e, "participants", 0, "athlete", "id")
        if tt == "Shooting Foul":
            pend = {"pa": inpa(_alt(_get(e, "coordinate", "x"), NO_COORD),
                               _alt(_get(e, "coordinate", "y"), NO_COORD))}
        elif _RE_FT_FIRST.search(tt) and pid0 is not None:
            t = _alt(abbr_of.get(_get(e, "team", "id")), "NA")
            mm = _RE_FT_COUNT.search(tt)
            n = int(mm.group(1)) if mm else 2
            sf = pend is not None
            pa = _alt(pend.get("pa") if pend is not None else None, False)
            _trip(pl.setdefault(pid0, _z9()), sf, pa, n)
            _trip(tm.setdefault(t, _z9()), sf, pa, n)
            pend = None
        elif (_get(e, "shootingPlay") is True) and ("Free Throw" not in tt) and pid0 is not None:
            t = _alt(abbr_of.get(_get(e, "team", "id")), "NA")
            m = _get(e, "scoringPlay") is True
            p3 = _get(e, "pointsAttempted") == 3
            x = _alt(_get(e, "coordinate", "x"), NO_COORD)
            y = _alt(_get(e, "coordinate", "y"), NO_COORD)
            pa = (not p3) and inpa(x, y)
            ra = (not p3) and ((((x - HOOP_X) * (x - HOOP_X)) + ((y - HOOP_Y) * (y - HOOP_Y))) <= RIM_R2)
            dr = "Driving" in tt
            aid = _get(e, "participants", 1, "athlete", "id")
            ast = (m and pa and (_RE_ASSIST.search(_alt(_get(e, "text"), "")) is not None)
                   and aid is not None)
            _bump(pl.setdefault(pid0, _z9()), dr, m, pa, ra)
            _bump(tm.setdefault(t, _z9()), dr, m, pa, ra)
            if ast:
                pl.setdefault(aid, _z9())["apa"] += 1
                tm[t]["apa"] += 1
        # any other play: no change

    out = []
    bp = _alt(_get(s, "boxscore", "players"), [])
    tms = [_get(b, "team", "abbreviation") for b in bp]
    for tb in bp:
        t = _get(tb, "team", "abbreviation")
        others = [a for a in tms if a != t]
        opp = others[0] if others else None
        st = _get(tb, "statistics", 0) or {}
        keys = st.get("keys") or []

        def ix(name, _keys=keys):
            return _keys.index(name) if name in _keys else None

        im = ix("minutes")
        ip = ix("points")
        ifg = ix("fieldGoalsMade-fieldGoalsAttempted")
        ift = ix("freeThrowsMade-freeThrowsAttempted")
        ir = ix("rebounds")
        ia = ix("assists")
        for a in (st.get("athletes") or []):
            stats = a.get("stats") or []
            if len(stats) == 0:
                continue                         # did not play
            mn = _stat(stats, im)
            if not (mn > 0):
                continue
            aid = _get(a, "athlete", "id")
            out.append({
                "g": g, "dt": dt, "slate": slate,
                "id": aid,
                "nm": _get(a, "athlete", "displayName"),
                "t": t, "opp": opp, "ha": home_away.get(t),
                "pos": _alt(_get(a, "athlete", "position", "abbreviation"), "F"),
                "st": 1 if _alt(a.get("starter"), False) else 0,
                "min": mn,
                "pts": _stat(stats, ip),
                "fga": _stat_part(stats, ifg, 1),
                "ftm": _stat_part(stats, ift, 0),
                "fta": _stat_part(stats, ift, 1),
                "reb": _stat(stats, ir),
                "ast": _stat(stats, ia),
                "c": dict(pl[aid]) if aid in pl else _z9(),
                "tm": dict(tm[t]) if t in tm else _z9(),
                "otm": dict(tm[opp]) if opp in tm else _z9(),
            })
    return out


# ==============================================================================
# Stage B: strictly prior features
# ==============================================================================

def _slate_sort_key(r):
    s = r.get("slate")
    return (s is not None, s if s is not None else "")


def _asof_row(r, P, T, L, LM):
    """Features for one row from the state of earlier slates (P players, T teams,
    L league sums, LM league player-minutes = team-games * 240)."""
    p = P.get(r.get("id"))
    o = T.get(r.get("opp"))
    me = T.get(r.get("t"))
    is_target = _alt(r.get("tg"), 0) == 1
    gms = p["gms"] if p is not None else 0
    mn = p["min"] if p is not None else 0
    pmin = (mn / gms) if gms > 0 else None
    pm = (0.5 * (sum(p["l5"]) / len(p["l5"])) + 0.5 * pmin) if gms > 0 else None
    h = p["h"] if p is not None else []
    t10 = {"min": sum(x[0] for x in h), "drv": sum(x[1] for x in h),
           "ptt": sum(x[2] for x in h), "sft": sum(x[3] for x in h)}

    def pv(k):
        return p[k] if p is not None else 0

    if gms == 0 or L["tg"] == 0:
        f = None
    else:
        f = {
            "drive36": ((p["drv"] + SHRINK_MIN * L["drv"] / LM) / (mn + SHRINK_MIN)) * 36,
            "paint36": ((p["pfa"] + p["sftp2"] + SHRINK_MIN * (L["pfa"] + L["sftp2"]) / LM)
                        / (mn + SHRINK_MIN)) * 36,
            "sfd36": ((p["sft"] + SHRINK_MIN * L["sft"] / LM) / (mn + SHRINK_MIN)) * 36,
            "rim36": ((p["ra"] + SHRINK_MIN * L["ra"] / LM) / (mn + SHRINK_MIN)) * 36,
            "apa36": ((p["apa"] + SHRINK_MIN * L["apa"] / LM) / (mn + SHRINK_MIN)) * 36,
            "dfr": ((p["sft"] + SHRINK_DFR * (L["sft"] / (L["pfa"] + L["sft"])))
                    / (p["pfa"] + p["sft"] + SHRINK_DFR)),
            "ppd": ((2 * p["drvm"] + SHRINK_PPD * (2 * L["drvm"] / L["drv"]))
                    / (p["drv"] + SHRINK_PPD)),
            "pshare": (p["pfa"] + PSHARE_NUM) / (p["fga"] + PSHARE_DEN),
            "mup": ((p["pts"] + SHRINK_MIN * L["pts"] / LM) / (mn + SHRINK_MIN)) * pm,
            "drive36_l10": ((t10["drv"] + SHRINK_MIN * L["drv"] / LM)
                            / (t10["min"] + SHRINK_MIN)) * 36,
            "paint36_l10": ((t10["ptt"] + SHRINK_MIN * (L["pfa"] + L["sftp2"]) / LM)
                            / (t10["min"] + SHRINK_MIN)) * 36,
            "sfd36_l10": ((t10["sft"] + SHRINK_MIN * L["sft"] / LM)
                          / (t10["min"] + SHRINK_MIN)) * 36,
        }

    opp_g = o["g"] if o is not None else 0
    if opp_g >= OPP_MIN_GAMES and L["tg"] > 0:
        Lp = L["pfa"] / L["tg"]
        Ld = L["drv"] / L["tg"]
        Ls = L["sft"] / L["tg"]
        oo = {
            "opa": math.log(((o["opfa"] + OPP_SHRINK_GAMES * Lp) / (o["g"] + OPP_SHRINK_GAMES)) / Lp),
            "odrv": math.log(((o["odrv"] + OPP_SHRINK_GAMES * Ld) / (o["g"] + OPP_SHRINK_GAMES)) / Ld),
            "osf": math.log(((o["osft"] + OPP_SHRINK_GAMES * Ls) / (o["g"] + OPP_SHRINK_GAMES)) / Ls),
            "opm": math.log(((o["opfm"] + OPP_SHRINK_GAMES * L["pfm"] / L["tg"])
                             / (o["opfa"] + OPP_SHRINK_GAMES * Lp)) / (L["pfm"] / L["pfa"])),
        }
    else:
        oo = None

    if L["tg"] > 0:
        lg = {"drive36": L["drv"] / LM * 36,
              "paint36": (L["pfa"] + L["sftp2"]) / LM * 36,
              "sfd36": L["sft"] / LM * 36}
    else:
        lg = None

    if is_target:
        act = None
        tgx = {"dt": _alt(r.get("dt"), None),
               "inj": _alt(r.get("inj"), None),
               "pm": _alt(r.get("pm"), None),
               "pos_known": r.get("pos_known"),          # passed through as-is
               "forecast_generated": _alt(r.get("forecast_generated"), None)}
    else:
        act = {"min": r.get("min"), "pts": r.get("pts"), "fta": r.get("fta"),
               "ast": r.get("ast"), "drv": _get(r, "c", "drv"), "ptt": r.get("ptt"),
               "sft": _get(r, "c", "sft")}
        tgx = None

    return {
        "g": r.get("g"), "slate": r.get("slate"), "id": r.get("id"), "nm": r.get("nm"),
        "t": r.get("t"), "opp": r.get("opp"), "ha": r.get("ha"), "pos": r.get("pos"),
        "tg": _alt(r.get("tg"), 0), "lt": _alt(r.get("lt"), 0),
        "gms": gms, "min": mn, "pmin": pmin, "pm": pm,
        "last": (p["last"] if p is not None else None),
        "last_t": (p["t"] if p is not None else None),
        "opp_gms": opp_g,
        "opp_last": (o["last"] if o is not None else None),
        "team_gms": (me["g"] if me is not None else 0),
        "lg_tg": L["tg"],
        "n": {"drv": pv("drv"), "drvm": pv("drvm"), "pfa": pv("pfa"), "sftp2": pv("sftp2"),
              "sft": pv("sft"), "fga": pv("fga"), "pts": pv("pts"), "apa": pv("apa"),
              "ra": pv("ra")},
        "f": f, "o": oo, "lg": lg, "act": act, "tgx": tgx,
    }


def stage_b(rows):
    """As-of features for every input row.

    rows = stage A rows (history) plus target rows (tg == 1).  Rows are stably
    sorted by slate (jq group_by).  For each slate, every row is emitted from the
    state built on earlier slates only; then the state is updated with that
    slate's history rows.  Targets never update the state.
    """
    prepared = []
    for r in rows:
        if r.get("tg") == 1:
            prepared.append(r)
        else:
            rr = dict(r)
            rr["ptt"] = r["c"]["pfa"] + r["c"]["sftp2"]     # paint-touch twin
            prepared.append(rr)
    prepared.sort(key=_slate_sort_key)                       # stable

    P = {}
    T = {}
    L = {"tg": 0, "pfa": 0, "pfm": 0, "drv": 0, "drvm": 0, "sft": 0, "sftp2": 0,
         "ra": 0, "apa": 0, "pts": 0, "ftm": 0}
    out = []
    n = len(prepared)
    i = 0
    while i < n:
        j = i
        key = _slate_sort_key(prepared[i])
        while j < n and _slate_sort_key(prepared[j]) == key:
            j += 1
        grp = prepared[i:j]
        LM = L["tg"] * TEAM_GAME_MIN

        # 1. emit the whole slate from the state of earlier slates
        for r in grp:
            out.append(_asof_row(r, P, T, L, LM))

        # 2. update players and the player-sourced league sums
        hist = [r for r in grp if _alt(r.get("tg"), 0) != 1]
        for r in hist:
            q = P.get(r["id"])
            c = r["c"]

            def qv(k, _q=q):
                return _q[k] if _q is not None else 0

            P[r["id"]] = {
                "gms": qv("gms") + 1,
                "min": qv("min") + r["min"],
                "pts": qv("pts") + r["pts"],
                "fga": qv("fga") + r["fga"],
                "ftm": qv("ftm") + r["ftm"],
                "drv": qv("drv") + c["drv"],
                "drvm": qv("drvm") + c["drvm"],
                "pfa": qv("pfa") + c["pfa"],
                "pfm": qv("pfm") + c["pfm"],
                "ra": qv("ra") + c["ra"],
                "sft": qv("sft") + c["sft"],
                "sftp2": qv("sftp2") + c["sftp2"],
                "apa": qv("apa") + c["apa"],
                "last": r["slate"],
                "t": r["t"],
                "h": ((q["h"] if q is not None else [])
                      + [[r["min"], c["drv"], r["ptt"], c["sft"]]])[-WINDOW_GAMES:],
                "l5": ((q["l5"] if q is not None else []) + [r["min"]])[-L5_GAMES:],
            }
            L["pts"] += r["pts"]
            L["ftm"] += r["ftm"]
            L["drvm"] += c["drvm"]
            L["sftp2"] += c["sftp2"]
            L["apa"] += c["apa"]

        # 3. update teams and the team-sourced league sums: one row per (game, team)
        firsts = {}
        for r in hist:
            k = str(r["g"]) + "|" + str(r["t"])
            if k not in firsts:
                firsts[k] = r
        for k in sorted(firsts):
            x = firsts[k]
            tt = T.get(x["t"])

            def tv(name, _tt=tt):
                return _tt[name] if _tt is not None else 0

            T[x["t"]] = {
                "g": tv("g") + 1,
                "pfa": tv("pfa") + x["tm"]["pfa"],
                "pfm": tv("pfm") + x["tm"]["pfm"],
                "drv": tv("drv") + x["tm"]["drv"],
                "sft": tv("sft") + x["tm"]["sft"],
                "opfa": tv("opfa") + x["otm"]["pfa"],
                "opfm": tv("opfm") + x["otm"]["pfm"],
                "odrv": tv("odrv") + x["otm"]["drv"],
                "osft": tv("osft") + x["otm"]["sft"],
                "last": x["slate"],
            }
            L["tg"] += 1
            L["pfa"] += x["tm"]["pfa"]
            L["pfm"] += x["tm"]["pfm"]
            L["drv"] += x["tm"]["drv"]
            L["sft"] += x["tm"]["sft"]
            L["ra"] += x["tm"]["ra"]
        i = j
    return out


# ==============================================================================
# Stage C: shadow rows
# ==============================================================================

def _ter(v, lo, hi):
    if v is None:
        return None
    if v < lo:
        return 0
    if v < hi:
        return 1
    return 2


def _now_utc():
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def stage_c(asof_rows, now_utc=None):
    """Shadow rows (schema cla233.nba06.v1) for slate targets.

    Only rows with tg == 1, lt == 0 and a forecast build time are emitted.
    Cuts are evaluated on unrounded values; stored values are rounded to 4 dp.
    """
    now = now_utc if now_utc is not None else _now_utc()
    out = []
    for r in asof_rows:
        tgx = r.get("tgx")
        if not (r.get("tg") == 1 and r.get("lt") == 0
                and _get(tgx, "forecast_generated") is not None):
            continue
        f = r.get("f")
        o = r.get("o")
        lg = r.get("lg")
        nn = r.get("n") or {}
        dp = days_between(r.get("slate"), r.get("last"))
        do = days_between(r.get("slate"), r.get("opp_last"))
        dp99 = dp if dp is not None else 99
        do99 = do if do is not None else 99

        if r["gms"] == 0:
            status = "NO_HISTORY"
        elif r["gms"] < MIN_GAMES_OK or f is None:
            status = "THIN_SAMPLE"
        elif dp99 > STALE_DAYS or do99 > STALE_DAYS:
            status = "OK_STALE"
        else:
            status = "OK"
        elig = status in ("OK", "OK_STALE")

        if elig:
            ter = {"drive": _ter(f["drive36"], CUT_DRIVE[0], CUT_DRIVE[1]),
                   "paint": _ter(f["paint36"], CUT_PAINT[0], CUT_PAINT[1]),
                   "fouldraw": _ter(f["sfd36"], CUT_FOULDRAW[0], CUT_FOULDRAW[1])}
        else:
            ter = {"drive": None, "paint": None, "fouldraw": None}

        opa = o["opa"] if o is not None else None
        flags = []
        if ter["drive"] == 2:
            flags.append("DRIVER_HI")
        if ter["drive"] == 0:
            flags.append("DRIVER_LO")
        if ter["paint"] == 2:
            flags.append("PAINT_HI")
        if ter["paint"] == 0:
            flags.append("PAINT_LO")
        if ter["fouldraw"] == 2:
            flags.append("FOULDRAW_HI")
        if ter["fouldraw"] == 0:
            flags.append("FOULDRAW_LO")
        if ter["fouldraw"] == 2:
            flags.append("S1_NO_CEILING_WATCH")
        if opa is not None and opa >= OPP_PAINT_OPEN_CUT:
            flags.append("OPP_PAINT_OPEN")
        if opa is not None and opa < OPP_PAINT_SHUT_CUT:
            flags.append("OPP_PAINT_SHUT")
        if dp99 > STALE_DAYS and r["gms"] > 0:
            flags.append("STALE_PLAYER_WINDOW")
        if do99 > STALE_DAYS:
            flags.append("STALE_OPP_WINDOW")
        if r.get("last_t") is not None and r.get("last_t") != r.get("t"):
            flags.append("TEAM_CHANGED")
        if _get(tgx, "pos_known") is False:
            flags.append("POS_DEFAULTED")
        if _get(tgx, "inj") == "Out":
            flags.append("LISTED_OUT")

        def fv(k, _f=f):
            return r4(_f[k]) if _f is not None else None

        def ov(k, _o=o):
            return r4(_o[k]) if _o is not None else None

        def lv(k, _lg=lg):
            return r4(_lg[k]) if _lg is not None else None

        t_k = kalshi_team(r.get("t")) or ""
        o_k = kalshi_team(r.get("opp")) or ""
        nm = r.get("nm") or ""
        out.append({
            "schema_version": SCHEMA_VERSION,
            "generated_at_utc": now,
            "sport": "NBA",
            "slate_date": r.get("slate"),
            "espn_event_id": r.get("g"),
            "tip_utc": _get(tgx, "dt"),
            "team": r.get("t"),
            "opponent": r.get("opp"),
            "home_away": r.get("ha"),
            "kalshi_teams": (o_k + t_k) if r.get("ha") == "home" else (t_k + o_k),
            "player_id": r.get("id"),
            "player_name": r.get("nm"),
            "player_key": player_key(nm),
            "kalshi_player_prefix": kalshi_player_prefix(nm, r.get("t")),
            "position": r.get("pos"),
            "tier": "pbp_twin" if r["gms"] > 0 else "none",
            "status": status,
            "asof_last_player_slate": r.get("last"),
            "asof_last_opp_slate": r.get("opp_last"),
            "days_since_player_game": dp,
            "days_since_opp_game": do,
            "games_prior": r["gms"],
            "minutes_prior": r["min"],
            "features": {
                "drive36": fv("drive36"),
                "paint36": fv("paint36"),
                "sfd36": fv("sfd36"),
                "rim36": fv("rim36"),
                "apa36": fv("apa36"),
                "dfr": fv("dfr"),
                "ppd": fv("ppd"),
                "pshare": fv("pshare"),
                "drive36_l10": fv("drive36_l10"),
                "paint36_l10": fv("paint36_l10"),
                "sfd36_l10": fv("sfd36_l10"),
                "score_mean_ctrl": fv("mup"),
                "lg_drive36": lv("drive36"),
                "lg_paint36": lv("paint36"),
                "lg_sfd36": lv("sfd36"),
                "opp_paint_allow": ov("opa"),
                "opp_drive_allow": ov("odrv"),
                "opp_sfoul_allow": ov("osf"),
                "opp_paint_fg_allow": ov("opm"),
                "opp_games_prior": r.get("opp_gms"),
                "n_drive_shots_prior": nn.get("drv"),
                "n_paint_touch_prior": (nn.get("pfa", 0) + nn.get("sftp2", 0)),
                "n_sfoul_trips_prior": nn.get("sft"),
                "drives_per36_exact": None,
                "paint_touches_per36_exact": None,
                "drive_foul_pct_exact": None,
                "pts_per_drive_exact": None,
            },
            "terciles": ter,
            "context": {
                "injury_status": _get(tgx, "inj"),
                "projected_minutes": r4(_get(tgx, "pm")),
                "forecast_generated": _get(tgx, "forecast_generated"),
            },
            "flags": flags,
            "applies_to": list(APPLIES_TO),
            "promoted": False,
            "action": "NONE",
            "leg_adjust_pp": 0.0,
            "max_stake_change_usd": 0.0,
            "notes": NOTES,
        })
    return out


# ==============================================================================
# Slate targets (scoreboard + production forecast file)
# ==============================================================================

def build_slate_targets(scoreboard, predictions, stage_a_rows):
    """One target per forecast player whose event is on the scoreboard.

    Position comes from the player's last stage A row in input order; a player
    with no row on disk gets "F" and pos_known = False.
    """
    ev = {}
    for e in (scoreboard.get("events") or []):
        comp = [{"ab": _get(x, "team", "abbreviation"), "ha": _get(x, "homeAway")}
                for x in (_get(e, "competitions", 0, "competitors") or [])]
        ev[e.get("id")] = {"tip": e.get("date"), "teams": comp}
    generated = predictions.get("generated")
    pos = {}
    for r in stage_a_rows:
        pos[r["id"]] = {"pos": r["pos"]}
    out = []
    for v in (predictions.get("players") or {}).values():
        g = v.get("event_id")
        e = ev.get(g)
        if e is None:
            continue
        t = v.get("team")
        pid = v.get("athlete_id")
        others = [x["ab"] for x in e["teams"] if x["ab"] != t]
        mine = [x for x in e["teams"] if x["ab"] == t]
        out.append({
            "tg": 1,
            "g": g,
            "dt": e["tip"],
            "slate": slate_of(e["tip"]),
            "id": pid,
            "nm": v.get("display"),
            "t": t,
            "opp": others[0] if others else None,
            "ha": mine[0]["ha"] if mine else None,
            "pos": _alt(_get(pos.get(pid), "pos"), "F"),
            "pos_known": pos.get(pid) is not None,
            "inj": v.get("injury_effective_status"),
            "pm": v.get("projected_minutes"),
            "forecast_generated": generated,
        })
    return out


# ==============================================================================
# Validator
# ==============================================================================

def validate_row(row):
    """Raise ValueError unless row is a well-formed, inert cla233.nba06.v1 row."""
    if not isinstance(row, dict):
        raise ValueError("row is not an object")
    if tuple(row.keys()) != TOP_KEYS:
        if set(row.keys()) != set(TOP_KEYS):
            raise ValueError("top-level keys differ: extra %s missing %s" % (
                sorted(set(row.keys()) - set(TOP_KEYS)),
                sorted(set(TOP_KEYS) - set(row.keys()))))
        raise ValueError("top-level keys are out of order")
    if row["schema_version"] != SCHEMA_VERSION:
        raise ValueError("schema_version must be %s" % SCHEMA_VERSION)
    if row["sport"] != "NBA":
        raise ValueError("sport must be NBA (core-six scope; this feed is NBA only)")
    if row["promoted"] is not False:
        raise ValueError("promoted must be false")
    if row["action"] != "NONE":
        raise ValueError("action must be NONE")
    for k in ("leg_adjust_pp", "max_stake_change_usd"):
        v = row[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != 0.0:
            raise ValueError("%s must be 0.0" % k)
    if row["tier"] not in TIERS:
        raise ValueError("unknown tier %r" % (row["tier"],))
    if row["status"] not in STATUSES:
        raise ValueError("unknown status %r" % (row["status"],))

    feats = row["features"]
    if not isinstance(feats, dict) or tuple(feats.keys()) != FEATURE_KEYS:
        raise ValueError("features must hold exactly the %d keys in order" % len(FEATURE_KEYS))
    if row["tier"] != "tracking_exact":
        for k in EXACT_KEYS:
            if feats[k] is not None:
                raise ValueError("%s must be null unless tier is tracking_exact" % k)

    ter = row["terciles"]
    if not isinstance(ter, dict) or tuple(ter.keys()) != TERCILE_KEYS:
        raise ValueError("terciles must hold drive, paint, fouldraw")
    for k in TERCILE_KEYS:
        if ter[k] not in (None, 0, 1, 2) or isinstance(ter[k], bool):
            raise ValueError("tercile %s must be null, 0, 1 or 2" % k)
    ctx = row["context"]
    if not isinstance(ctx, dict) or tuple(ctx.keys()) != CONTEXT_KEYS:
        raise ValueError("context keys differ")

    flags = row["flags"]
    if not isinstance(flags, list):
        raise ValueError("flags must be a list")
    for fl in flags:
        if fl not in KNOWN_FLAGS:
            raise ValueError("unknown flag %r" % (fl,))
    if len(set(flags)) != len(flags):
        raise ValueError("duplicate flag")
    elig = row["status"] in ("OK", "OK_STALE")
    if not elig:
        for fl in flags:
            if fl in PLAYER_FLAGS:
                raise ValueError("player flag %s on a %s row" % (fl, row["status"]))
        for k in TERCILE_KEYS:
            if ter[k] is not None:
                raise ValueError("tercile set on a %s row" % row["status"])
    if ("S1_NO_CEILING_WATCH" in flags) != ("FOULDRAW_HI" in flags):
        raise ValueError("S1_NO_CEILING_WATCH must be present exactly when FOULDRAW_HI is")
    pairs = (("DRIVER_HI", "drive", 2), ("DRIVER_LO", "drive", 0),
             ("PAINT_HI", "paint", 2), ("PAINT_LO", "paint", 0),
             ("FOULDRAW_HI", "fouldraw", 2), ("FOULDRAW_LO", "fouldraw", 0))
    for fl, k, val in pairs:
        if (fl in flags) != (ter[k] == val and ter[k] is not None):
            raise ValueError("flag %s disagrees with tercile %s" % (fl, k))
    if not isinstance(row["applies_to"], list):
        raise ValueError("applies_to must be a list")
    return True


# ==============================================================================
# Exact tier: contract for real NBA tracking fields (no data on disk yet)
# ==============================================================================

def load_exact_tier(tracking_rows, slate_date):
    """Convert one as-of NBA Stats snapshot into the four *_exact fields.

    Intended source: `leaguedashptstats` with PtMeasureType=Drives and
    PtMeasureType=Possessions, PerMode=Totals, joined on PLAYER_ID, requested with
    a DateTo strictly before the slate date.  The field names used here (PLAYER_ID,
    MIN, DRIVES, DRIVE_PTS, DRIVE_PF, PAINT_TOUCHES) come from memory of the
    nba_api schema and are UNVERIFIED: web access is withheld in the research
    runner and no tracking file is on disk.  Check them against a live response
    before use.  `date_to` is added by the collector (the DateTo of the request).

    PLAYER_ID is an NBA Stats id, not the ESPN athlete id used by the shadow rows;
    the caller must re-key the result through an id crosswalk before
    apply_exact_tier.  No crosswalk file exists yet.

    Raises ValueError for any row whose date_to is missing or >= slate_date
    (a snapshot that could contain the slate's own games).
    """
    out = {}
    for row in tracking_rows:
        d = row.get("date_to")
        if d is None or d >= slate_date:
            raise ValueError("tracking row for player %r has date_to %r, not before slate %s"
                             % (row.get("PLAYER_ID"), d, slate_date))
        pid = str(row.get("PLAYER_ID"))
        mn = float(row.get("MIN") or 0)
        drives = float(row.get("DRIVES") or 0)
        dpts = row.get("DRIVE_PTS")
        dpf = row.get("DRIVE_PF")
        ptch = row.get("PAINT_TOUCHES")
        out[pid] = {
            "drives_per36_exact": r4(drives / mn * 36) if mn > 0 else None,
            "paint_touches_per36_exact": (r4(float(ptch) / mn * 36)
                                          if (mn > 0 and ptch is not None) else None),
            "drive_foul_pct_exact": (r4(float(dpf) / drives)
                                     if (drives > 0 and dpf is not None) else None),
            "pts_per_drive_exact": (r4(float(dpts) / drives)
                                    if (drives > 0 and dpts is not None) else None),
        }
    return out


def apply_exact_tier(shadow_row, exact):
    """Return a copy of shadow_row with the four *_exact fields filled from
    exact[player_id] and tier set to tracking_exact.  Flags, terciles, status and
    the inert fields are not touched: the exact tier has no validated cuts, so it
    cannot raise or clear a flag.  A player absent from `exact` is returned
    unchanged (still a copy)."""
    row = copy.deepcopy(shadow_row)
    ex = exact.get(str(row.get("player_id")))
    if ex is None:
        return row
    for k in EXACT_KEYS:
        row["features"][k] = ex.get(k)
    row["tier"] = "tracking_exact"
    return row


# ==============================================================================
# I/O, guards, comparison
# ==============================================================================

def _guard_input(path):
    """Refuse database files outright."""
    low = str(path).lower()
    if low.endswith(_FORBIDDEN_SUFFIXES):
        raise ValueError("refusing to open a database file: %s" % path)
    return path


def _check_out_path(path):
    """The output must resolve under research/claude_architect/reports/."""
    real = os.path.realpath(path)
    _guard_input(real)
    if _REPORTS_MARKER not in real:
        raise ValueError("output must be under research/claude_architect/reports/: %s" % path)
    return real


def _read_json(path):
    _guard_input(path)
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _read_jsonl(path):
    _guard_input(path)
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _jq_numbers(obj, keep_float=("leg_adjust_pp", "max_stake_change_usd")):
    """Print integral floats as integers, the way jq does (30.0 -> 30), except the
    two inert fields, which jq prints as 0.0."""
    if isinstance(obj, dict):
        return {k: (v if k in keep_float else _jq_numbers(v, keep_float)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_jq_numbers(v, keep_float) for v in obj]
    if isinstance(obj, float) and math.isfinite(obj) and obj.is_integer() and abs(obj) < 1e15:
        return int(obj)
    return obj


def _dumps(row):
    return json.dumps(_jq_numbers(row), ensure_ascii=False, separators=(",", ":"))


def _diff(a, b, tol=0.0, path="$", out=None, cap=10):
    """List of differences between two JSON values (at most `cap`).  Numbers are
    compared within tol; booleans and nulls strictly; object key order counts."""
    if out is None:
        out = []
    if len(out) >= cap:
        return out
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        if a is not b:
            out.append("%s: %r != %r" % (path, a, b))
        return out
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if not (abs(a - b) <= tol):
            out.append("%s: %r != %r" % (path, a, b))
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        if list(a.keys()) != list(b.keys()):
            out.append("%s: keys %r != %r" % (path, list(a.keys()), list(b.keys())))
            return out
        for k in a:
            _diff(a[k], b[k], tol, path + "." + str(k), out, cap)
        return out
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append("%s: length %d != %d" % (path, len(a), len(b)))
            return out
        for idx in range(len(a)):
            _diff(a[idx], b[idx], tol, "%s[%d]" % (path, idx), out, cap)
        return out
    if a != b:
        out.append("%s: %r != %r" % (path, a, b))
    return out


def _strip_generated(rows):
    out = []
    for r in rows:
        rr = dict(r)
        rr["generated_at_utc"] = None
        out.append(rr)
    return out


# ==============================================================================
# Self-test and CLI
# ==============================================================================

def selftest():
    """Compare the three stages with the jq outputs stored in tests/."""
    here = os.path.dirname(os.path.abspath(__file__))
    tdir = os.path.join(here, "tests")
    checks = []

    a = stage_a(_read_json(os.path.join(tdir, "fixture_summary.json")))
    checks.append(("stage A equals tests/out_stage_a.jsonl (exact)",
                   _diff(a, _read_jsonl(os.path.join(tdir, "out_stage_a.jsonl")), 0.0)))

    rows = (_read_jsonl(os.path.join(tdir, "fixture_stage_a_rows.jsonl"))
            + _read_jsonl(os.path.join(tdir, "fixture_targets.jsonl")))
    b = stage_b(rows)
    checks.append(("stage B equals tests/out_stage_b.jsonl (floats within 1e-9)",
                   _diff(b, _read_jsonl(os.path.join(tdir, "out_stage_b.jsonl")), 1e-9)))

    c = stage_c(b)
    gold_c = _read_jsonl(os.path.join(tdir, "out_stage_c.jsonl"))
    checks.append(("stage C equals tests/out_stage_c.jsonl (generated_at_utc ignored)",
                   _diff(_strip_generated(c), _strip_generated(gold_c), 1e-9)))

    bad = []
    for r in c:
        try:
            validate_row(r)
        except ValueError as exc:
            bad.append("%s: %s" % (r.get("player_id"), exc))
    checks.append(("every stage C row passes validate_row", bad))

    bad = []
    for r in gold_c:
        try:
            validate_row(r)
        except ValueError as exc:
            bad.append("%s: %s" % (r.get("player_id"), exc))
    checks.append(("every jq stage C golden row passes validate_row", bad))

    n_pass = 0
    n_fail = 0
    for name, diffs in checks:
        if diffs:
            n_fail += 1
            print("FAIL  " + name)
            for d in diffs:
                print("        " + d)
        else:
            n_pass += 1
            print("PASS  " + name)
    print("selftest: %d PASS, %d FAIL" % (n_pass, n_fail))
    return 0 if n_fail == 0 else 1


def build(summaries_glob, scoreboard_path, predictions_path, out_path):
    """Full run: summaries -> stage A -> targets -> stage B -> stage C -> JSONL."""
    real_out = _check_out_path(out_path)
    files = sorted(glob.glob(summaries_glob))
    if not files:
        raise ValueError("no summary file matches %s" % summaries_glob)
    hist = []
    for p in files:
        hist.extend(stage_a(_read_json(p)))
    targets = build_slate_targets(_read_json(scoreboard_path), _read_json(predictions_path), hist)
    rows = stage_c(stage_b(hist + targets))
    for r in rows:
        validate_row(r)
    with open(real_out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(_dumps(r) + "\n")
    return {"summaries": len(files), "history_rows": len(hist), "targets": len(targets),
            "shadow_rows": len(rows), "out": real_out}


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="CLA-233 drives / paint-touch shadow feed (NBA-06). Log only.")
    ap.add_argument("--selftest", action="store_true",
                    help="compare the three stages with the jq goldens in tests/")
    ap.add_argument("--summaries", help="glob of ESPN summary JSON files")
    ap.add_argument("--scoreboard", help="ESPN scoreboard JSON for the slate")
    ap.add_argument("--predictions", help="production forecast JSON for the slate")
    ap.add_argument("--out", help="output JSONL under research/claude_architect/reports/")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if not (args.summaries and args.scoreboard and args.predictions and args.out):
        ap.error("--summaries, --scoreboard, --predictions and --out are all required "
                 "(or use --selftest)")
    info = build(args.summaries, args.scoreboard, args.predictions, args.out)
    print(json.dumps(info))
    return 0


if __name__ == "__main__":
    sys.exit(main())
