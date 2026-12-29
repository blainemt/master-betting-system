#!/usr/bin/env python3
"""CLA-237 prototype (catalog row NBA-10): opponent free-throw drawing and CTG usage.

READ THIS FIRST
---------------
* The jq stage programs saved beside this file are the reference implementation:
  stage1_games.jq, stage1b_ctg.jq, stage2_state.jq, stage3_shadow.jq and
  stage4_postmortem.jq. They ran in the worker session, on real data and on the
  fixtures under tests/, and every number in the CLA-237 report comes from them.
* This Python port has NOT been executed in the worker session. The runner
  refuses every python3 form, so no line below has been run. It was written
  against the jq bodies and against the jq outputs saved as goldens.
* The first action for whoever picks this up is to run the tests:

      python3 -m unittest test_ft_usage_shadow -v

  Fix the port until every test passes. Where the port and a jq stage disagree,
  the jq stage is right.

What it does
------------
Shadow and post-mortem only. Files in, JSONL out. It opens no SQLite database,
makes no network call, imports no production module, places nothing, and never
changes a probability, a stake or a leg list. Every row it writes carries
promoted=false, action="NONE", leg_adjust_pp=0 and max_stake_change_usd=0.

  stage 1   parse_summary    ESPN NBA summary JSON -> one game line with player
                             box lines (FTM, FTA, TOV, PF included)
  stage 1b  parse_ctg        Cleaning the Glass CSV snapshot -> tagged rows
  stage 2   build_state      games strictly before a cutoff slate date -> league
                             row, team rows (free-throw allowance and drawing
                             indices), player rows (last-20 window features)
  stage 3   shadow_rows      state + vendor rows + forecast + scoreboards ->
                             one shadow row per forecast player (cla237.nba10.v1)
  stage 4   postmortem_rows  state at the settled date + that date's box lines ->
                             points-miss decomposition (cla237.nba10.pm.v1)

Point-in-time rules
-------------------
* A game enters the state only when its slate date (tip UTC minus 10 hours) is
  strictly before the cutoff.
* The vendor snapshot is attached only when its capture time is strictly before
  the forecast build time (vendor_asof_ok). Joined to earlier games it leaks.

Known places where the port is more lenient than jq on malformed input (the
results are identical on well-formed files): a stat name missing from an ESPN
header is read as "0" where jq would stop; a vendor row with a null usage gives
a null gap where jq would stop; a league rate of zero gives null indices.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import math
import re
import sys

# ----------------------------------------------------------------------------
# Constants (same values as the jq stages)
# ----------------------------------------------------------------------------
SCHEMA = "cla237.nba10.v1"
PM_SCHEMA = "cla237.nba10.pm.v1"
FEATURE_SET = "nba10_opp_ft_drawing_ctg_usage"

MIN_PLAYER_GAMES = 8      # games played before a player row exists
MIN_TEAM_GAMES = 8        # team games before an index exists (also for the last-10 block)
WINDOW = 20               # player window: last games played
TEAM_WINDOW = 10          # team short window
STINGY = 0.95             # opponent free-throw allowance index below this = stingy
SOFT = 1.10               # index at or above this = soft
FT_DEP_HIGH = 1.3         # free-throw share of points / FT_DEP_NORM
PF36_HIGH = 4.0           # fouls per 36 minutes
DRAW_HIGH = 1.05          # opponent free-throw drawing index
LOW_MINUTES = 12          # mean minutes below this -> status LOW_MINUTES
LOW_SAMPLE = 12           # window games below this -> flag FT_LOW_SAMPLE
FT_DEP_NORM = 0.17        # league free-throw share of points used as the unit
PSA_PRIOR_PTS = 114.9     # shrinkage: points added to the season sum
PSA_PRIOR_ATT = 100       # shrinkage: shot attempts added to the season sum
PASS_THROUGH = 0.47       # CLA-147 section 5.1 team-level pass-through coefficient
FLOOR_P = 0.85            # production P(points >= k) at or above this = floor rung
CEIL_P = 0.15             # at or below this = ceiling rung
RUNGS = (5, 10, 15, 20, 25, 30, 35, 40, 45)
BP87_POINTS_NO_MIN_RUNG = 35   # BP-87 refuses points NO below this rung
VENDOR_STALE_DAYS = 7
USAGE_GAP_PTS = 4.0
SLATE_OFFSET_HOURS = 10
FTA_WEIGHT = 0.44
VENDOR_SOURCE = "cleaning_the_glass"

ESPN_TO_KALSHI = {"NY": "NYK", "UTAH": "UTA", "WSH": "WAS", "GS": "GSW", "NO": "NOP", "SA": "SAS"}
CTG_CITY_TO_ESPN = {
    "Atlanta": "ATL", "Boston": "BOS", "Brooklyn": "BKN", "Charlotte": "CHA", "Chicago": "CHI",
    "Cleveland": "CLE", "Dallas": "DAL", "Denver": "DEN", "Detroit": "DET", "Golden State": "GS",
    "Houston": "HOU", "Indiana": "IND", "LA Clippers": "LAC", "LA Lakers": "LAL", "Memphis": "MEM",
    "Miami": "MIA", "Milwaukee": "MIL", "Minnesota": "MIN", "New Orleans": "NO", "New York": "NY",
    "Oklahoma City": "OKC", "Orlando": "ORL", "Philadelphia": "PHI", "Phoenix": "PHX",
    "Portland": "POR", "Sacramento": "SAC", "San Antonio": "SA", "Toronto": "TOR", "Utah": "UTAH",
    "Washington": "WSH",
}
SUFFIXES = ("jr", "sr", "ii", "iii", "iv")
POSITION_CODES = ("PG", "SG", "SF", "PF")
POINTS_MARKETS = ("player_points", "points", "pts", "kxnbapts", "kxnbaptsprot")
LEG_FLAG_KEYS = ("F1_stingy_ft_floor", "F2_soft_ft_ceiling", "F3_high_foul_points",
                 "F4_foul_trouble_matchup")
APPLIES_TO = ["kalshi_nba_points_yes_prot", "kalshi_nba_points_no", "kalshi_nba_yes_prot_any_stat",
              "dabble_nba_points", "prebet_audit", "post_mortem"]
NOTES = ("shadow only - box-score twin of CTG columns - never changes a probability or stake "
         "or leg list")


# ----------------------------------------------------------------------------
# jq-compatible helpers
# ----------------------------------------------------------------------------
def jq_round(x):
    """C round(): halves go away from zero. Python's round() goes to even, so it is not used."""
    if x is None:
        return None
    x = float(x)
    if math.isnan(x) or math.isinf(x):
        return x
    lo = math.floor(x)
    frac = x - lo
    if frac > 0.5 or (frac == 0.5 and x > 0):
        out = float(lo + 1)
    else:
        out = float(lo)
    if out == 0.0:
        out = math.copysign(0.0, x)
    return out


def r4(x):
    """jq `. * 10000 | round / 10000`; None stays None."""
    if x is None:
        return None
    return jq_round(x * 10000) / 10000


def _alt(value, default):
    """jq `value // default`: null and false both fall through."""
    if value is None or value is False:
        return default
    return value


def _add(values):
    """jq `add`: a plain left fold (not Python's compensated sum); None for an empty list."""
    total = None
    for v in values:
        if v is None:
            continue
        total = v if total is None else total + v
    return total


def _sm(values):
    """jq `(map(f) | add) // 0`."""
    return _alt(_add(values), 0)


def _rat(a, b):
    """jq `if $b > 0 then $a / $b else null end`."""
    if b is not None and b > 0:
        return a / b
    return None


def _jq_order(v):
    """Sort key in jq's order: null < false < true < numbers < strings."""
    if v is None:
        return (0, 0)
    if v is False:
        return (1, 0)
    if v is True:
        return (2, 0)
    if isinstance(v, (int, float)):
        return (3, v)
    return (4, str(v))


def _max_by(rows, field):
    """jq `max_by(.field)`: on ties the last maximum wins."""
    best = rows[0]
    for row in rows:
        if _jq_order(row.get(field)) >= _jq_order(best.get(field)):
            best = row
    return best


def _ascii_lower(s):
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


def _ascii_upper(s):
    return "".join(chr(ord(c) - 32) if "a" <= c <= "z" else c for c in s)


_NUM_RE = re.compile(r"^-?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][-+]?[0-9]+)?$")


def _tonumber(v):
    """jq `tonumber?`: the number, or None when the value does not parse."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, str) and _NUM_RE.match(v):
        f = float(v)
        if f.is_integer() and abs(f) < 1e15:
            return int(f)
        return f
    return None


def slate_date(iso_utc):
    """Tip time (UTC, minute resolution) minus 10 hours, as YYYY-MM-DD."""
    t = _dt.datetime.strptime(iso_utc[:16], "%Y-%m-%dT%H:%M")
    return (t - _dt.timedelta(hours=SLATE_OFFSET_HOURS)).strftime("%Y-%m-%d")


def _ts(stamp):
    """jq `.[0:19] + "Z" | fromdateiso8601`: the first 19 characters read as UTC."""
    return _dt.datetime.strptime(stamp[:19], "%Y-%m-%dT%H:%M:%S")


def _day(date_str):
    return _dt.datetime.strptime(date_str, "%Y-%m-%d")


# ----------------------------------------------------------------------------
# Name and ticker keys
# ----------------------------------------------------------------------------
def name_tokens(name):
    """jq `nkey` of stage 3: ASCII lower case, keep a-z and spaces, split on spaces."""
    cleaned = re.sub(r"[^a-z ]", "", _ascii_lower(name or ""))
    return [tok for tok in cleaned.split(" ") if tok]


def strip_suffix(tokens):
    """jq `nosfx`: drop a trailing jr / sr / ii / iii / iv when another token remains."""
    if len(tokens) > 1 and tokens[-1] in SUFFIXES:
        return list(tokens[:-1])
    return list(tokens)


def kalshi_player_key(name):
    """First initial + every remaining name token, upper case (BBAKER, TDASILVA)."""
    toks = strip_suffix(name_tokens(name))
    if not toks:
        return ""
    return _ascii_upper(toks[0][0:1] + "".join(toks[1:]))


def kalshi_player_key_alt(name):
    """First initial + last name token only (TSILVA): Kalshi sometimes drops middle words."""
    toks = strip_suffix(name_tokens(name))
    if not toks:
        return ""
    return _ascii_upper(toks[0][0:1] + toks[-1])


def ticker_player_token(ticker):
    """Return (team_code, player_token) from a Kalshi NBA player-prop ticker.

    KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-30 -> ("TOR", "IQUICKLEY"). A trailing
    jersey number is removed; when there is no number, a trailing PG / SG / SF / PF
    (used by a few tickers in place of the number) is removed. Team codes are
    Kalshi codes (NYK, UTA, WAS, GSW, NOP, SAS differ from ESPN). Returns
    (None, None) when the ticker does not have that shape.
    """
    parts = (ticker or "").split("-")
    if len(parts) < 3:
        return (None, None)
    m = re.match(r"^([A-Z]{3})([A-Z]+)([0-9]*)$", parts[2])
    if not m:
        return (None, None)
    team, token, jersey = m.group(1), m.group(2), m.group(3)
    if not jersey and len(token) > 3 and token[-2:] in POSITION_CODES:
        token = token[:-2]
    return (team, token)


# ----------------------------------------------------------------------------
# Stage 1: ESPN summary -> game line
# ----------------------------------------------------------------------------
def parse_summary(doc):
    """Mirror of stage1_games.jq. Returns one game dict."""
    header = doc.get("header") or {}
    competitions = header.get("competitions") or []
    comp = competitions[0] if competitions else {}
    competitors = comp.get("competitors")
    if competitors is None:
        raise ValueError("summary has no header.competitions[0].competitors")
    teams = []
    for c in competitors:
        team = c.get("team") or {}
        score = _tonumber(_alt(c.get("score"), "0"))
        if score is None:
            raise ValueError("score is not a number")
        teams.append({"a": team.get("abbreviation"), "tid": team.get("id"),
                      "ha": c.get("homeAway"), "s": score})
    box = doc.get("boxscore") or {}
    tb = []
    for t in (box.get("teams") or []):
        st = {}
        for item in (t.get("statistics") or []):
            st[item.get("name")] = item.get("displayValue")
        tb.append({"a": (t.get("team") or {}).get("abbreviation"),
                   "pf": _tonumber(st.get("fouls")),
                   "ttov": _tonumber(st.get("totalTurnovers")),
                   "tech": _tonumber(st.get("totalTechnicalFouls"))})
    players = []
    for grp in (box.get("players") or []):
        tcode = (grp.get("team") or {}).get("abbreviation")
        stats_blocks = grp.get("statistics") or []
        block = stats_blocks[0] if stats_blocks else {}
        names = block.get("names") or []
        for a in (block.get("athletes") or []):
            st = a.get("stats") or []
            if len(st) == 0:
                continue

            def g(key, _st=st, _names=names):
                if key not in _names:
                    return "0"
                i = _names.index(key)
                return _alt(_st[i] if i < len(_st) else None, "0")

            def n(key):
                return _alt(_tonumber(g(key)), 0)

            def sp(key, i):
                pieces = str(g(key)).split("-")
                piece = pieces[i] if i < len(pieces) else None
                return _alt(_tonumber(piece), 0)

            ath = a.get("athlete") or {}
            players.append({
                "t": tcode, "id": ath.get("id"), "n": ath.get("displayName"),
                "pos": (ath.get("position") or {}).get("abbreviation"), "s": a.get("starter"),
                "min": n("MIN"), "pts": n("PTS"), "reb": n("REB"), "ast": n("AST"),
                "tov": n("TO"), "pf": n("PF"), "fgm": sp("FG", 0), "fga": sp("FG", 1),
                "ftm": sp("FT", 0), "fta": sp("FT", 1), "tpm": sp("3PT", 0),
            })
    return {"id": header.get("id"), "dt": comp.get("date"), "teams": teams, "tb": tb,
            "players": players}


# ----------------------------------------------------------------------------
# Stage 1b: Cleaning the Glass snapshot CSVs -> tagged rows
# ----------------------------------------------------------------------------
def _ctg_num(text):
    """jq `gsub("[%+]"; "") | tonumber? // null`."""
    if text is None:
        return None
    return _tonumber(re.sub(r"[%+]", "", text))


def parse_ctg(players_csv_text, four_factors_csv_text):
    """Mirror of stage1b_ctg.jq. Player rows first, then team rows, in file order.

    Fields are split on plain commas, as in the jq (the vendor files quote nothing).
    Rows with the wrong field count, the headers and the league Average row are dropped.
    """
    rows = []
    for line in (players_csv_text or "").splitlines():
        c = line.split(",")
        if c[0] == "Player" or len(c) != 16:
            continue
        rows.append({
            "kind": "ctg_player", "key": re.sub(r"[^a-z]", "", _ascii_lower(c[0])), "name": c[0],
            "ctg_team": c[2], "pos": c[3], "min": _ctg_num(c[4]), "mpg": _ctg_num(c[5]),
            "usage_rank": _ctg_num(c[6]), "usage": _ctg_num(c[7]), "psa": _ctg_num(c[9]),
            "tov_pct": _ctg_num(c[15]),
        })
    for line in (four_factors_csv_text or "").splitlines():
        c = line.split(",")
        if c[0] == "Team" or c[0] == "Average" or len(c) != 25:
            continue
        rows.append({
            "kind": "ctg_team", "team": CTG_CITY_TO_ESPN.get(c[0], "UNMAPPED:" + c[0]),
            "ctg_name": c[0], "off_ft_rate_rank": _ctg_num(c[13]), "off_ft_rate": _ctg_num(c[14]),
            "def_ft_rate_rank": _ctg_num(c[23]), "def_ft_rate": _ctg_num(c[24]),
        })
    return rows


# ----------------------------------------------------------------------------
# Stage 2: as-of state
# ----------------------------------------------------------------------------
def _zs():
    return {"n": 0, "fga": 0, "fta": 0, "ftm": 0, "tov": 0, "pf": 0, "pts": 0, "min": 0}


def _acc(s, r):
    r = r or {}
    out = {"n": s["n"] + 1}
    for k in ("fga", "fta", "ftm", "tov", "pf", "pts", "min"):
        v = r.get(k)
        out[k] = s[k] if v is None else s[k] + v
    return out


def _fold(rows, side):
    s = _zs()
    for r in rows:
        s = _acc(s, r.get(side))
    return s


def _idx(s, la):
    if s["n"] >= MIN_TEAM_GAMES and s["fga"] > 0 and la is not None and la != 0:
        return (s["fta"] / s["fga"]) / la
    return None


def _blk(rows):
    out = {"n": len(rows)}
    for k in ("min", "pts", "fga", "fta", "ftm", "tov", "pf", "reb", "ast", "pu", "ud"):
        out[k] = _sm([r.get(k) for r in rows])
    return out


def build_state(games, cutoff):
    """Mirror of stage2_state.jq.

    games: stage-1 game dicts. cutoff: slate date YYYY-MM-DD; only games whose slate
    date is strictly earlier are used. Returns the league row, then team rows sorted
    by team code, then player rows sorted by player id (as strings).
    """
    G = []
    for g in games:
        if not isinstance(g, dict) or "teams" not in g:
            continue
        sd = slate_date(g["dt"])
        if sd < cutoff:
            gg = dict(g)
            gg["sd"] = sd
            G.append(gg)

    TG0 = []
    for g in G:
        for me in g["teams"]:
            for op in g["teams"]:
                if op["a"] == me["a"]:
                    continue
                pl = [p for p in g["players"] if p["t"] == me["a"]]
                TG0.append({
                    "g": g["id"], "dt": g["dt"], "sd": g["sd"], "t": me["a"], "opp": op["a"],
                    "ha": me["ha"],
                    "o": {"fga": _sm([p["fga"] for p in pl]), "fta": _sm([p["fta"] for p in pl]),
                          "ftm": _sm([p["ftm"] for p in pl]), "tov": _sm([p["tov"] for p in pl]),
                          "pf": _sm([p["pf"] for p in pl]), "pts": me["s"],
                          "min": _sm([p["min"] for p in pl])},
                })
    TGL = {}
    for r in TG0:
        TGL[r["g"] + "|" + r["t"]] = r
    TG = []
    for r in TG0:
        other = TGL.get(r["g"] + "|" + r["opp"])
        rr = dict(r)
        rr["d"] = other["o"] if other is not None else None
        TG.append(rr)

    L = _fold(TG, "o")
    la = _rat(L["fta"], L["fga"])
    out = [{
        "kind": "league", "cutoff": cutoff,
        "last_d": max([g["sd"] for g in G]) if G else None,
        "games": len(G), "L": L, "la": la, "ftm_per_fga": _rat(L["ftm"], L["fga"]),
        "psa": _rat(L["pts"], L["fga"] + FTA_WEIGHT * L["fta"]),
    }]

    by_team = {}
    for r in TG:
        by_team.setdefault(r["t"], []).append(r)
    for t in sorted(by_team, key=_jq_order):
        a = sorted(by_team[t], key=lambda r: r["dt"])
        c = a[-1]
        D = _fold(a, "d")
        O = _fold(a, "o")
        D10 = _fold(a[-TEAM_WINDOW:], "d")
        O10 = _fold(a[-TEAM_WINDOW:], "o")
        out.append({
            "kind": "team", "team": c["t"], "n": len(a), "last_g": c["g"], "last_d": c["sd"],
            "D": D, "O": O, "D10": D10, "O10": O10,
            "ft_allow_idx": _idx(D, la), "ft_allow_idx_l10": _idx(D10, la),
            "ft_draw_idx": _idx(O, la), "ft_draw_idx_l10": _idx(O10, la),
            "pf_pg": _rat(O["pf"], O["n"]), "opp_fta_pg": _rat(D["fta"], D["n"]),
        })

    PG = []
    for g in G:
        for p in g["players"]:
            if not (_alt(p.get("min"), 0) > 0):
                continue
            tg = TGL.get(g["id"] + "|" + p["t"])
            if tg is None:
                continue
            o = tg["o"]
            tpu = o["fga"] + FTA_WEIGHT * o["fta"] + o["tov"]
            row = dict(p)
            row.update({"g": g["id"], "dt": g["dt"], "sd": g["sd"],
                        "pu": p["fga"] + FTA_WEIGHT * p["fta"] + p["tov"],
                        "ud": p["min"] * tpu / (o["min"] / 5)})
            PG.append(row)
    by_id = {}
    for r in PG:
        by_id.setdefault(r["id"], []).append(r)
    for pid in sorted(by_id, key=_jq_order):
        h = sorted(by_id[pid], key=lambda r: r["dt"])
        if len(h) < MIN_PLAYER_GAMES:
            continue
        c = h[-1]
        w = h[-WINDOW:]
        W = _blk(w)
        S = _blk(h)
        if not (W["min"] > 0):
            continue
        wu = [(jq_round(r["pu"] / r["ud"] * 1000) / 1000) if r["ud"] > 0 else None for r in w]
        wv = [u for u in wu if u is not None]
        um = (_add(wv) / len(wv)) if len(wv) > 0 else 0
        psa = (S["pts"] + PSA_PRIOR_PTS) / (S["fga"] + FTA_WEIGHT * S["fta"] + PSA_PRIOR_ATT)
        mup = W["pts"] / W["n"]
        mpu = (W["fga"] + FTA_WEIGHT * W["fta"]) / W["n"] * psa
        if len(wv) > 2 and um > 0:
            ucv = math.sqrt(_add([(u - um) * (u - um) for u in wv]) / (len(wv) - 1)) / um
        else:
            ucv = None
        last5 = h[-5:]
        out.append({
            "kind": "player", "id": c["id"], "name": c["n"], "team": c["t"], "pos": c.get("pos"),
            "np": len(h), "last_g": c["g"], "last_d": c["sd"], "W": W, "S": S,
            "wp": [r["pts"] for r in w], "wm": [r["min"] for r in w], "wu": wu,
            "feat": {
                "mean_min_l20": W["min"] / W["n"],
                "mean_pts_l20": mup,
                "mean_ftm_l20": W["ftm"] / W["n"],
                "mean_fta_l20": W["fta"] / W["n"],
                "ft_dep": (W["ftm"] / max(W["pts"], 1)) / FT_DEP_NORM,
                "ft_pct_l20": _rat(W["ftm"], W["fta"]),
                "pf36": W["pf"] * 36 / W["min"],
                "usage_twin": _rat(W["pu"], W["ud"]),
                "usage_cv": ucv,
                "psa_shrunk": psa,
                "mean_pts_usage": mpu,
                "umu": math.log((mpu + 1) / (mup + 1)),
                "start_share_l5": _add([1 if r.get("s") else 0 for r in last5]) / len(last5),
            },
        })
    return out


# ----------------------------------------------------------------------------
# Stage 3: shadow rows
# ----------------------------------------------------------------------------
def vendor_asof_ok(manifest, forecast_generated):
    """Leak guard for the vendor snapshot.

    True only when the manifest is a Cleaning the Glass manifest whose captured_at_utc
    is strictly before the forecast build time. Both stamps are compared on their first
    19 characters (YYYY-MM-DDTHH:MM:SS), as the jq does.
    """
    if not manifest or not forecast_generated:
        return False
    if manifest.get("source") != VENDOR_SOURCE:
        return False
    captured = manifest.get("captured_at_utc")
    if not captured:
        return False
    return _ts(captured) < _ts(forecast_generated)


def _band(idx):
    if idx is None:
        return None
    if idx < STINGY:
        return "stingy"
    if idx >= SOFT:
        return "soft"
    return "neutral"


def _events(scoreboards):
    """All scoreboard events, de-duplicated by id (first seen wins), sorted by id."""
    seen = {}
    for sb in (scoreboards or []):
        if not isinstance(sb, dict) or "events" not in sb:
            continue
        for ev in (sb.get("events") or []):
            eid = ev.get("id")
            if eid in seen:
                continue
            status = ((ev.get("status") or {}).get("type") or {}).get("name")
            competitors = ((ev.get("competitions") or [{}])[0]).get("competitors") or []
            seen[eid] = {
                "id": eid, "st": _alt(status, ""), "pd": slate_date(ev["date"]),
                "teams": [{"a": (c.get("team") or {}).get("abbreviation"), "ha": c.get("homeAway")}
                          for c in competitors],
            }
    return [seen[k] for k in sorted(seen, key=_jq_order)]


def _leg_flags(iD, iO, feat):
    return {
        "F1_stingy_ft_floor": iD < STINGY,
        "F2_soft_ft_ceiling": iD >= SOFT and feat["ft_dep"] >= FT_DEP_HIGH,
        "F3_high_foul_points": feat["pf36"] >= PF36_HIGH,
        "F4_foul_trouble_matchup": (feat["pf36"] >= PF36_HIGH and iO is not None
                                    and iO >= DRAW_HIGH),
    }


def shadow_rows(state, ctg_rows, manifest, forecast, scoreboards, now_utc=None):
    """Mirror of stage3_shadow.jq. One row per forecast player, in forecast order.

    state: rows from build_state for the slate date. ctg_rows: rows from parse_ctg
    (may be empty). manifest: the vendor manifest dict or None. forecast: the
    production forecast document (date, generated, players). scoreboards: list of
    ESPN scoreboard documents covering every date since the oldest team last_d.
    now_utc: optional stamp (string or datetime) for generated_at_utc.
    """
    league = next((r for r in state if r.get("kind") == "league"), None)
    if league is None:
        raise ValueError("state has no league row")
    ST = {}
    TM = {}
    for r in state:
        if r.get("kind") == "player":
            ST[r["id"]] = r
        elif r.get("kind") == "team":
            TM[r["team"]] = r
    P = list((forecast.get("players") or {}).values())
    slate = forecast["date"]
    gen_src = _alt(forecast.get("generated"), forecast.get("fetched_at"))
    if gen_src is None:
        raise ValueError("forecast has neither generated nor fetched_at")
    vok = manifest if vendor_asof_ok(manifest, gen_src) else None
    CP = {}
    CT = {}
    for r in (ctg_rows or []):
        if r.get("kind") == "ctg_player":
            CP.setdefault(r["key"], []).append(r)
        elif r.get("kind") == "ctg_team":
            CT[r["team"]] = r
    EV = _events(scoreboards)
    ET = {}
    for p in P:
        eid = p.get("event_id")
        ET[eid] = sorted(set(ET.get(eid, []) + [p.get("team")]), key=_jq_order)

    def miss(t):
        if t is None or TM.get(t) is None:
            return None
        ld = TM[t]["last_d"]
        count = 0
        for ev in EV:
            if re.search("POSTPONED|CANCELED", ev["st"]):
                continue
            if not any(x["a"] == t for x in ev["teams"]):
                continue
            if ev["pd"] > ld and ev["pd"] < slate:
                count += 1
        return count

    if now_utc is None:
        stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    elif isinstance(now_utc, str):
        stamp = now_utc
    else:
        stamp = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    rows = []
    for p in P:
        team = p.get("team")
        aid = _alt(p.get("athlete_id"), "none")
        s = ST.get(aid)
        e = next((ev for ev in EV if ev["id"] == p.get("event_id")), None)
        opp = None
        if e is not None:
            others = [x["a"] for x in e["teams"] if x["a"] != team]
            opp = others[0] if others else None
        if opp is None or opp is False:
            others = [t for t in ET.get(p.get("event_id"), []) if t != team]
            opp = others[0] if others else None
        o = TM.get(opp) if opp is not None else None
        tm = TM.get(team)
        tmiss = miss(team)
        omiss = miss(opp)

        if p.get("injury_effective_status") == "Out":
            status = "PLAYER_OUT"
        elif s is None:
            status = "NO_HISTORY"
        elif o is None or o.get("ft_allow_idx") is None:
            status = "NO_OPP_HISTORY"
        elif s["feat"]["mean_min_l20"] < LOW_MINUTES:
            status = "LOW_MINUTES"
        else:
            status = "OK"
        ok = status == "OK"

        nk = name_tokens(p.get("display") or "")
        ns = strip_suffix(nk)
        if vok is None:
            cc = []
        else:
            cc = CP.get("".join(nk)) or CP.get("".join(ns)) or []
        if len(cc) == 0:
            cv = None
        else:
            want = ESPN_TO_KALSHI.get(team, team)
            same_team = [r for r in cc if r.get("ctg_team") == want]
            cv = same_team[0] if same_team else _max_by(cc, "min")
        cto = CT.get(opp) if (vok is not None and opp is not None) else None
        ctt = CT.get(team) if vok is not None else None

        f = s.get("feat") if s is not None else None
        iD = o.get("ft_allow_idx") if o is not None else None
        iO = o.get("ft_draw_idx") if o is not None else None
        LF = _leg_flags(iD, iO, f) if ok else None

        markets = p.get("markets") or {}
        points = markets.get("player_points") or {}
        pmf = _alt(points.get("pmf"), None)
        rungs = []
        if pmf is not None and ok:
            for k in RUNGS:
                py = 1 - _alt(_add(pmf[0:k]), 0)
                if py >= FLOOR_P:
                    reg = "floor"
                elif py <= CEIL_P:
                    reg = "ceiling"
                else:
                    continue
                rflags = []
                if reg == "floor" and LF["F1_stingy_ft_floor"]:
                    rflags.append("F1")
                if reg == "ceiling" and LF["F2_soft_ft_ceiling"]:
                    rflags.append("F2")
                if LF["F3_high_foul_points"]:
                    rflags.append("F3")
                if reg == "floor" and LF["F4_foul_trouble_matchup"]:
                    rflags.append("F4")
                rungs.append({
                    "market": "player_points", "k": k, "region": reg,
                    "side": "yes" if reg == "floor" else "no",
                    "prod_p": r4(py if reg == "floor" else 1 - py),
                    "flags": rflags,
                    "bp87_refuses_no": reg == "ceiling" and k < BP87_POINTS_NO_MIN_RUNG,
                })

        if f is None:
            exp = None
        else:
            pm = _alt(p.get("projected_minutes"), None)
            if pm is not None and f["mean_min_l20"] > 0:
                fb = f["mean_ftm_l20"] * pm / f["mean_min_l20"]
            else:
                fb = None
            exp = {
                "ftm_exp_base": r4(fb),
                "ft_pts_shift": (r4(fb * PASS_THROUGH * (iD - 1))
                                 if (fb is not None and iD is not None) else None),
                "pts_usage_gap": r4(f["mean_pts_usage"] - f["mean_pts_l20"]),
            }

        if vok is None:
            ctg = None
        else:
            cvd = cv or {}
            if (cv is not None and f is not None and f.get("usage_twin") is not None
                    and cvd.get("usage") is not None):
                gap = r4(f["usage_twin"] * 100 - cvd["usage"])
            else:
                gap = None
            ctg = {
                "snapshot_date": vok.get("snapshot_date"),
                "captured_at_utc": vok.get("captured_at_utc"),
                "age_days": (_day(slate) - _day(vok["snapshot_date"])).days,
                "garbage_time_filter_verified": False,
                "player_matched": cv is not None,
                "multi_row": len(cc) > 1,
                "usage": _alt(cvd.get("usage"), None),
                "usage_rank": _alt(cvd.get("usage_rank"), None),
                "psa": _alt(cvd.get("psa"), None),
                "tov_pct": _alt(cvd.get("tov_pct"), None),
                "mpg": _alt(cvd.get("mpg"), None),
                "usage_gap_pts": gap,
                "opp_def_ft_rate": _alt((cto or {}).get("def_ft_rate"), None),
                "opp_def_ft_rate_rank": _alt((cto or {}).get("def_ft_rate_rank"), None),
                "own_off_ft_rate": _alt((ctt or {}).get("off_ft_rate"), None),
                "own_off_ft_rate_rank": _alt((ctt or {}).get("off_ft_rate_rank"), None),
            }

        flags = []
        if LF is not None and LF["F1_stingy_ft_floor"]:
            flags.append("FT_STINGY_OPP")
        if LF is not None and LF["F2_soft_ft_ceiling"]:
            flags.append("FT_SOFT_OPP_FT_SCORER")
        if LF is not None and LF["F3_high_foul_points"]:
            flags.append("FT_HIGH_FOUL")
        if LF is not None and LF["F4_foul_trouble_matchup"]:
            flags.append("FT_FOUL_TROUBLE_MATCHUP")
        if (_alt(tmiss, 0) + _alt(omiss, 0)) > 0:
            flags.append("FT_STALE_STATE")
        if s is not None and s["W"]["n"] < LOW_SAMPLE:
            flags.append("FT_LOW_SAMPLE")
        if s is not None and s.get("team") != team:
            flags.append("FT_TEAM_CHANGED")
        if ctg is not None and ctg["age_days"] > VENDOR_STALE_DAYS:
            flags.append("FT_VENDOR_STALE")
        if (ctg is not None and ctg["usage_gap_pts"] is not None
                and abs(ctg["usage_gap_pts"]) >= USAGE_GAP_PTS):
            flags.append("FT_USAGE_GAP")

        home_away = None
        if e is not None:
            mine = [x for x in e["teams"] if x["a"] == team]
            home_away = _alt(mine[0]["ha"] if mine else None, None)

        if tm is not None and o is not None and None not in (
                tm.get("ft_draw_idx"), tm.get("ft_allow_idx"), o.get("ft_draw_idx"),
                o.get("ft_allow_idx")):
            game_ft_idx = r4((tm["ft_draw_idx"] + tm["ft_allow_idx"] + o["ft_draw_idx"]
                              + o["ft_allow_idx"]) / 4)
        else:
            game_ft_idx = None

        if f is None:
            player_block = None
        else:
            player_block = {"n20": s["W"]["n"]}
            for key, value in f.items():
                player_block[key] = r4(value)

        rows.append({
            "schema_version": SCHEMA,
            "feature_set": FEATURE_SET,
            "mode": "shadow",
            "generated_at_utc": stamp,
            "forecast_generated_utc": _alt(forecast.get("generated"), None),
            "sport": "NBA",
            "slate_date": slate,
            "espn_event_id": p.get("event_id"),
            "tip_utc": p.get("game_tip_utc"),
            "team": team,
            "opponent": opp,
            "home_away": home_away,
            "player_id": p.get("athlete_id"),
            "player_name": p.get("display"),
            "player_key": "".join(nk),
            "player_key_nosuffix": "".join(ns),
            "kalshi_team": ESPN_TO_KALSHI.get(team, team),
            "kalshi_player_key": kalshi_player_key(p.get("display") or ""),
            "kalshi_player_key_alt": kalshi_player_key_alt(p.get("display") or ""),
            "injury_status": p.get("injury_effective_status"),
            "injury_asof_utc": _alt(forecast.get("injuries_asof"), None),
            "status": status,
            "asof_last_game_date": _alt(s.get("last_d"), None) if s is not None else None,
            "asof_games": _alt(s.get("np"), None) if s is not None else None,
            "state_cutoff": league.get("cutoff"),
            "state_last_date": league.get("last_d"),
            "team_games_missing": tmiss,
            "opp_games_missing": omiss,
            "league_fta_per_fga": r4(league.get("la")),
            "opp": None if o is None else {
                "team": opp, "n_games": o.get("n"), "last_game_date": o.get("last_d"),
                "ft_allow_idx": r4(o.get("ft_allow_idx")),
                "ft_allow_idx_l10": r4(o.get("ft_allow_idx_l10")),
                "ft_draw_idx": r4(o.get("ft_draw_idx")),
                "ft_draw_idx_l10": r4(o.get("ft_draw_idx_l10")),
                "band": _band(o.get("ft_allow_idx")),
            },
            "own": None if tm is None else {
                "n_games": tm.get("n"), "last_game_date": tm.get("last_d"),
                "ft_draw_idx": r4(tm.get("ft_draw_idx")),
                "ft_allow_idx": r4(tm.get("ft_allow_idx")),
            },
            "game_ft_idx": game_ft_idx,
            "player": player_block,
            "ctg": ctg,
            "exp": exp,
            "prod": {
                "pts_mean": r4(points.get("mean")),
                "pts_sd": r4(points.get("predictive_sd")),
                "projected_minutes": r4(p.get("projected_minutes")),
            },
            "rungs": rungs,
            "leg_flags": LF,
            "flags": flags,
            "applies_to": list(APPLIES_TO),
            "promoted": False,
            "action": "NONE",
            "leg_adjust_pp": 0,
            "max_stake_change_usd": 0,
            "notes": NOTES,
        })
    return rows


# ----------------------------------------------------------------------------
# Stage 4: post-mortem rows
# ----------------------------------------------------------------------------
def postmortem_rows(state, games, cutoff):
    """Mirror of stage4_postmortem.jq.

    state must have been built with the same cutoff (the settled slate date), so that
    it holds only games before that date. Rows are written for every player with
    minutes in a game on that slate date who has a state row. The four components
    (minutes, ft_attempts, ft_makes, shooting) sum to points minus the window mean.
    """
    league = next((r for r in state if r.get("kind") == "league"), None)
    if league is None or league.get("cutoff") != cutoff:
        raise ValueError("state cutoff differs from settled date")
    ST = {}
    TM = {}
    for r in state:
        if r.get("kind") == "player":
            ST[r["id"]] = r
        elif r.get("kind") == "team":
            TM[r["team"]] = r
    lft = league["L"]["ftm"] / league["L"]["fta"]
    la = league["la"]
    rows = []
    for g in games:
        if not isinstance(g, dict) or "teams" not in g:
            continue
        if slate_date(g["dt"]) != cutoff:
            continue
        tt = [t["a"] for t in g["teams"]]
        for b in g["players"]:
            if not (_alt(b.get("min"), 0) > 0):
                continue
            s = ST.get(b["id"])
            if s is None:
                continue
            others = [t for t in tt if t != b["t"]]
            opp = others[0] if others else None
            o = TM.get(opp)
            mates = [p for p in g["players"] if p["t"] == b["t"]]
            tfga = _add([p.get("fga") for p in mates])
            if tfga is not None and tfga > 0:
                real = _add([p.get("fta") for p in mates]) / tfga / la
            else:
                real = None
            W = s["W"]
            f = s["feat"]
            mp = W["pts"] / W["n"]
            mm = W["min"] / W["n"]
            ppm = W["pts"] / W["min"]
            ftp = (W["ftm"] / W["fta"]) if W["fta"] > 0 else lft
            c1 = (b["min"] - mm) * ppm
            c2 = (b["fta"] - (W["fta"] / W["min"]) * b["min"]) * ftp
            c3 = b["ftm"] - b["fta"] * ftp
            c4 = (b["pts"] - b["ftm"]) - ((W["pts"] - W["ftm"]) / W["min"]) * b["min"]
            dl = b["pts"] - mp
            iD = _alt(o.get("ft_allow_idx"), None) if o is not None else None
            iO = _alt(o.get("ft_draw_idx"), None) if o is not None else None
            if iD is None or mm < LOW_MINUTES:
                lf = None
            else:
                lf = _leg_flags(iD, iO, f)
            if dl >= 0:
                pm_class = "none"
            else:
                comps = [("minutes", c1), ("ft_attempts", c2), ("ft_makes", c3), ("shooting", c4)]
                pm_class = min(comps, key=lambda kv: kv[1])[0]   # first minimum, as jq min_by
            rows.append({
                "schema_version": PM_SCHEMA,
                "slate_date": cutoff,
                "espn_event_id": g["id"],
                "team": b["t"],
                "opponent": opp,
                "player_id": b["id"],
                "player_name": b["n"],
                "player_key": re.sub(r"[^a-z]", "", _ascii_lower(b["n"] or "")),
                "pre": {
                    "mean_pts_l20": r4(mp), "mean_min_l20": r4(mm),
                    "mean_ftm_l20": r4(f.get("mean_ftm_l20")), "ft_dep": r4(f.get("ft_dep")),
                    "pf36": r4(f.get("pf36")), "usage_twin": r4(f.get("usage_twin")),
                    "opp_ft_allow_idx": r4(iD), "opp_ft_draw_idx": r4(iO), "leg_flags": lf,
                },
                "act": {"min": b["min"], "pts": b["pts"], "fga": b["fga"], "fta": b["fta"],
                        "ftm": b["ftm"], "pf": b["pf"]},
                "team_ft_realised_idx": r4(real),
                "pm": {"pts_delta": r4(dl), "minutes": r4(c1), "ft_attempts": r4(c2),
                       "ft_makes": r4(c3), "shooting": r4(c4)},
                "foul_trouble": bool(b["pf"] >= 5 or (b["pf"] >= 4 and b["min"] < 0.75 * mm)),
                "pm_class": pm_class,
            })
    return rows


# ----------------------------------------------------------------------------
# Consumer helpers (parlay builder, Dabble 16-leg builder, pre-bet audit)
# ----------------------------------------------------------------------------
def usable(row):
    """A consumer may read flags only from rows of this schema with status OK."""
    return bool(row) and row.get("schema_version") == SCHEMA and row.get("status") == "OK"


def is_stale(row):
    """True when a team in the game has games missing from the state."""
    return "FT_STALE_STATE" in (row.get("flags") or [])


def _is_points(market):
    return (market or "").lower() in POINTS_MARKETS


def leg_flags_for(row, market, side):
    """Flags that apply to one candidate leg, as a list drawn from F1..F4.

    F1 points YES; F2 points NO; F3 any points leg; F4 any YES leg (any stat).
    market: forecast market name (player_points, player_rebounds, ...) or a Kalshi
    series (KXNBAPTS, KXNBAPTSPROT). side: yes / no. Returns [] for rows that are
    not usable. The result is a label: while promoted is false it changes nothing.
    """
    if not usable(row):
        return []
    lf = row.get("leg_flags") or {}
    side_l = (side or "").lower()
    pts = _is_points(market)
    out = []
    if pts and side_l == "yes" and lf.get("F1_stingy_ft_floor"):
        out.append("F1")
    if pts and side_l == "no" and lf.get("F2_soft_ft_ceiling"):
        out.append("F2")
    if pts and lf.get("F3_high_foul_points"):
        out.append("F3")
    if side_l == "yes" and lf.get("F4_foul_trouble_matchup"):
        out.append("F4")
    return out


def audit_note(row):
    """One line for the pre-bet audit print. Display only."""
    head = "NBA-10 shadow %s %s vs %s" % (row.get("player_name"), row.get("team"),
                                          row.get("opponent"))
    if not usable(row):
        return "%s: status %s, no flags evaluated, action NONE, $0" % (head, row.get("status"))
    o = row.get("opp") or {}
    pl = row.get("player") or {}
    ctg = row.get("ctg") or {}
    lf = row.get("leg_flags") or {}
    on = [key.split("_")[0] for key in LEG_FLAG_KEYS if lf.get(key)]
    parts = [
        head,
        "opp FT allowance idx %s (%s), draw idx %s" % (o.get("ft_allow_idx"), o.get("band"),
                                                       o.get("ft_draw_idx")),
        "ft_dep %s, pf36 %s, usage twin %s" % (pl.get("ft_dep"), pl.get("pf36"),
                                               pl.get("usage_twin")),
    ]
    if ctg.get("player_matched"):
        parts.append("CTG usage %s (gap %s pts, snapshot %s, %s d old, filter unverified)" % (
            ctg.get("usage"), ctg.get("usage_gap_pts"), ctg.get("snapshot_date"),
            ctg.get("age_days")))
    else:
        parts.append("CTG usage not attached")
    parts.append("flags %s" % (",".join(on) if on else "none"))
    parts.append("games missing from state: team %s, opp %s" % (row.get("team_games_missing"),
                                                               row.get("opp_games_missing")))
    parts.append("action NONE, $0")
    return "; ".join(parts).replace("\n", " ")


def assert_never_acts(row):
    """Raise AssertionError unless the row is a pure shadow row."""
    if row.get("mode") != "shadow":
        raise AssertionError("mode is not shadow")
    if row.get("promoted") is not False:
        raise AssertionError("promoted is not false")
    if row.get("action") != "NONE":
        raise AssertionError("action is not NONE")
    if row.get("leg_adjust_pp") != 0:
        raise AssertionError("leg_adjust_pp is not 0")
    if row.get("max_stake_change_usd") != 0:
        raise AssertionError("max_stake_change_usd is not 0")
    return True


# ----------------------------------------------------------------------------
# File helpers and command line
# ----------------------------------------------------------------------------
def _jq_numbers(x):
    """Write whole-number floats as integers, as jq prints them."""
    if isinstance(x, bool):
        return x
    if isinstance(x, float):
        if math.isfinite(x) and x == math.floor(x) and abs(x) < 1e17:
            return int(x)
        return x
    if isinstance(x, dict):
        return {k: _jq_numbers(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jq_numbers(v) for v in x]
    return x


def dumps(row):
    return json.dumps(_jq_numbers(row), separators=(",", ":"), ensure_ascii=False)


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


def _read_text(path):
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def _emit(rows):
    for row in rows:
        sys.stdout.write(dumps(row) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-237 NBA-10 shadow prototype (never acts)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("games", help="stage 1: ESPN summary files -> game lines")
    a.add_argument("summaries", nargs="+")

    a = sub.add_parser("ctg", help="stage 1b: vendor CSVs -> tagged rows")
    a.add_argument("--players", required=True)
    a.add_argument("--four-factors", required=True)

    a = sub.add_parser("state", help="stage 2: games before a cutoff -> state rows")
    a.add_argument("--games", required=True)
    a.add_argument("--cutoff", required=True, help="slate date YYYY-MM-DD")

    a = sub.add_parser("shadow", help="stage 3: state + forecast -> shadow rows")
    a.add_argument("--state", required=True)
    a.add_argument("--forecast", required=True)
    a.add_argument("--scoreboard", nargs="*", default=[])
    a.add_argument("--ctg", default=None)
    a.add_argument("--manifest", default=None)
    a.add_argument("--now", default=None, help="stamp for generated_at_utc")

    a = sub.add_parser("postmortem", help="stage 4: state at the settled date -> post-mortem rows")
    a.add_argument("--state", required=True)
    a.add_argument("--games", required=True)
    a.add_argument("--cutoff", required=True, help="settled slate date YYYY-MM-DD")

    args = ap.parse_args(argv)
    if args.cmd == "games":
        _emit(parse_summary(read_json(path)) for path in args.summaries)
    elif args.cmd == "ctg":
        _emit(parse_ctg(_read_text(args.players), _read_text(args.four_factors)))
    elif args.cmd == "state":
        _emit(build_state(read_jsonl(args.games), args.cutoff))
    elif args.cmd == "shadow":
        _emit(shadow_rows(
            read_jsonl(args.state),
            read_jsonl(args.ctg) if args.ctg else [],
            read_json(args.manifest) if args.manifest else None,
            read_json(args.forecast),
            [read_json(path) for path in args.scoreboard],
            now_utc=args.now))
    elif args.cmd == "postmortem":
        _emit(postmortem_rows(read_jsonl(args.state), read_jsonl(args.games), args.cutoff))
    return 0


if __name__ == "__main__":
    sys.exit(main())
