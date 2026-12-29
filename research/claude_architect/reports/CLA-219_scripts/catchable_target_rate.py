#!/usr/bin/env python3
"""CLA-219 prototype: NFL-03 catchable target rate (SHADOW ONLY).

Standard library only. No database, no network, no trading call. PROMOTED is a
constant False: this module writes context rows and notes, it never changes a
leg probability, a stake, a rung or a leg set.

EXECUTION STATUS (2026-12-27): Python was refused by the research runner in the
session that wrote this file, so THIS FILE HAS NOT BEEN RUN. Every number in the
CLA-219 report came from the jq reference programs in README.md, which did run.
The functions below restate those programs one for one; the unit tests in
test_catchable_target_rate.py assert the jq run's golden values. Run the tests
before trusting any output of this file.

Three information tiers, best first:
  charted   - FTN `is_catchable_ball` joined to play-by-play (catalog NFL-03).
              The files are not readable from this repository today.
  text_twin - official play text (ESPN summaries): every targeted pass is
              classed CMP / PD / CLEAN / HIT / INT. "Uncatchable-like" is
              CLEAN + HIT. Not a charted flag: drops count as uncatchable.
  box_twin  - weekly box score: catch rate over depth-expected (croe), its
              8-game minus 16-game change (catch heat), shrunk catch rate.

Usage:
  python3 catchable_target_rate.py text   --espn 'data/raw/grading/espn_nfl_*.json' --out plays.jsonl
  python3 catchable_target_rate.py build  --weekly W2025.csv W2026.csv --games nfl_games.csv --season 2026 --out feat.jsonl
  python3 catchable_target_rate.py shadow --weekly ... --games ... --plays plays.jsonl --week 16 \
          --generated-at 2026-12-27T13:36:00Z --out shadow.jsonl
"""
from __future__ import annotations

import argparse
import csv
import glob
import gzip
import json
import math
import re
from datetime import datetime, timezone

try:  # Python 3.9+
    from zoneinfo import ZoneInfo
    _ET = ZoneInfo("America/New_York")
except Exception:  # pragma: no cover - fallback keeps the module importable
    _ET = None

SCHEMA_VERSION = "cla219.nfl03.v1"
PROMOTED = False  # hard constant

# ---- constants (all fitted on seasons before the test seasons; see report section 3) ----
XLINE = {  # expected catch rate = a + b * depth of target (2020-2021 player-seasons)
    "WR": (0.8374219624811632, -0.01798687149401677),
    "TE": (0.7623674849112099, -0.01148887449256867),
}
K_CROE = {"WR": 234.0, "TE": 92.0}       # shrinkage (targets) for croe
K_CR8 = {"WR": 47.0, "TE": 195.0}        # shrinkage (targets) for the raw catch rate cr8
PI = {"WR": 0.6424282855236825, "TE": 0.6798666666666666}  # league catch rate 2020-2021
HEAT_CUTS = {"WR": (-0.0025, 0.0035), "TE": (-0.0084, 0.0027)}  # cold <= lo, hot >= hi
PROFILE_CUT = {"WR": 0.619, "TE": 0.680}  # cr8 below this = cold-catch (deep, high-volume) profile
DEFAULT_ADOT = 9.0
MIN_PRIOR_GAMES = 4
MIN_VOL4 = 3.0
TEXT_K_RECV, TEXT_MIN_RECV = 40.0, 15     # receiver text targets
TEXT_K_TEAM, TEXT_MIN_TEAM = 100.0, 60    # team text targets
CHART_K = {"WR": 60.0, "TE": 60.0}        # placeholder until charted data is measured
TOP_RUNG = {"rec_yards": 100.0, "receptions": 8.0}
STATUSES = ("OK", "LOW_VOLUME", "NO_HISTORY")
TEXT_CLASSES = ("CMP", "PD", "CLEAN", "HIT", "INT", "NOTGT")
ESPN_TO_NFLVERSE = {"WSH": "WAS", "LAR": "LA"}

# ---------------------------------------------------------------- text twin --
_NM = r"[A-Z][a-z]{0,2}\.(?:St\. )?[A-Z][A-Za-z'\-]+"
_RE_SKIP = re.compile(r"No Play|spiked")
_RE_QB = re.compile(r"(?P<q>[A-Z][a-z]{0,2}\.[A-Za-z'\-]+) pass ")
_RE_DEPTH = re.compile(r" pass (?:incomplete )?(?P<d>short|deep)")
_RE_INT_TGT = re.compile(r"intended for (?P<r>" + _NM + r")")
_RE_INC = re.compile(
    r" pass incomplete(?: short| deep)?(?: left| middle| right)? to (?P<r>" + _NM + r")(?P<rest>.*)")
_RE_CMP = re.compile(r" pass(?: short| deep)?(?: left| middle| right)? to (?P<r>" + _NM + r")")
_SUFFIX = re.compile(r"^(Jr\.?|Sr\.?|II|III|IV|V)$")


def classify_pass_text(text):
    """Class of one official play description, or None when it is not a counted pass.

    CMP   completion (catchable by definition)
    PD    incomplete, a defender is credited in parentheses right after the target
    HIT   incomplete, no defender, quarterback hit as he threw (square brackets)
    CLEAN incomplete, nobody credited: off-target throw, drop or miscommunication
    INT   intercepted; the target is the "intended for" name when present
    NOTGT incomplete with no target named (throwaway / batted at the line)
    None  nullified by penalty ("No Play"), spike, two-point try, or not a pass
    """
    if not text:
        return None
    t = text.split("TWO-POINT CONVERSION")[0]
    if _RE_SKIP.search(t) or " pass " not in t:
        return None
    mq = _RE_QB.search(t)
    md = _RE_DEPTH.search(t)
    q = mq.group("q") if mq else None
    dep = md.group("d") if md else None
    if "INTERCEPTED" in t:
        m = _RE_INT_TGT.search(t)
        cls, r = "INT", (m.group("r") if m else None)
    elif " pass incomplete" in t:
        m = _RE_INC.search(t)
        if m is None:
            cls, r = "NOTGT", None
        else:
            rest, r = m.group("rest"), m.group("r")
            cls = "PD" if rest.startswith(" (") else ("HIT" if rest.startswith(" [") else "CLEAN")
    else:
        m = _RE_CMP.search(t)
        if m is None:
            return None
        cls, r = "CMP", m.group("r")
    return {"cls": cls, "r": (r.replace(" ", "") if r else None), "q": q, "dep": dep}


def short_key(text_name):
    """'Ja.Williams' -> 'J.Williams'; 'A.St.Brown' stays 'A.St.Brown'."""
    parts = text_name.split(".")
    return text_name[0:1] + "." + ".".join(parts[1:])


def short_name(full_name):
    """'Amon-Ra St. Brown' -> 'A.St.Brown'; 'Chris Godwin Jr.' -> 'C.Godwin'."""
    p = full_name.split(" ")
    return p[0][0:1] + "." + "".join(x for x in p[1:] if not _SUFFIX.match(x))


def espn_plays(summary):
    """Classified targeted and untargeted passes of one ESPN summary dict."""
    out = []
    gid = (summary.get("header") or {}).get("id")
    wk = (summary.get("header") or {}).get("week")
    for drive in ((summary.get("drives") or {}).get("previous") or []):
        tm = ((drive.get("team") or {}).get("abbreviation"))
        tm = ESPN_TO_NFLVERSE.get(tm, tm)
        for play in (drive.get("plays") or []):
            c = classify_pass_text(play.get("text"))
            if c is not None:
                out.append({"kind": "pl", "id": gid, "wk": wk, "tm": tm, "q": c["q"],
                            "r": c["r"], "dep": c["dep"], "cls": c["cls"]})
    return out


def text_counts(plays):
    """Counts over targeted plays (r is not None). NOTGT rows never enter a denominator."""
    c = {"n": 0, "cmp": 0, "pd": 0, "clean": 0, "hit": 0, "itc": 0}
    key = {"CMP": "cmp", "PD": "pd", "CLEAN": "clean", "HIT": "hit", "INT": "itc"}
    for p in plays:
        if p.get("r") is None or p.get("cls") not in key:
            continue
        c["n"] += 1
        c[key[p["cls"]]] += 1
    return c


def shrunk_dev(bad, n, league, k, min_n):
    """(bad + k*league)/(n + k) - league, or None below min_n."""
    if n is None or n < min_n or league is None:
        return None
    return (bad + k * league) / (n + k) - league


def text_state(recv, team, league_uncatch):
    """Text-twin block of a shadow row. recv/team are text_counts() dicts of PRIOR weeks."""
    recv = recv or {"n": 0, "cmp": 0, "pd": 0, "clean": 0, "hit": 0, "itc": 0}
    team = team or {"n": 0, "clean": 0, "hit": 0}
    rdev = shrunk_dev(recv["clean"] + recv["hit"], recv["n"], league_uncatch, TEXT_K_RECV, TEXT_MIN_RECV)
    tdev = shrunk_dev(team["clean"] + team["hit"], team["n"], league_uncatch, TEXT_K_TEAM, TEXT_MIN_TEAM)
    twin = None if league_uncatch is None else 1.0 - league_uncatch - (rdev or 0.0)
    return {"league_uncatch": league_uncatch, "n_tgt": recv["n"], "cmp": recv["cmp"], "pd": recv["pd"],
            "clean": recv["clean"], "hit": recv["hit"], "itc": recv["itc"], "uncatch_dev": rdev,
            "team_n": team["n"], "team_uncatch_dev": tdev, "catchable_twin": twin}


# ------------------------------------------------------------- charted tier --
def _truthy(v):
    return str(v).strip().lower() in ("1", "true", "t", "yes")


def charted_counts(rows):
    """Catalog NFL-03 definition on FTN charting joined to play-by-play.

    Each row needs: receiver_player_id (from play-by-play), is_catchable_ball,
    is_throw_away, is_drop, is_contested_ball (FTN), qb_spike (play-by-play).
    FTN stores False on plays with no target, so rows without a receiver are
    skipped: never divide by all charted rows. Throwaways and spikes are skipped.
    """
    n = c = drops = cont = 0
    for r in rows:
        if not r.get("receiver_player_id"):
            continue
        if _truthy(r.get("is_throw_away")) or _truthy(r.get("qb_spike")):
            continue
        n += 1
        c += 1 if _truthy(r.get("is_catchable_ball")) else 0
        drops += 1 if _truthy(r.get("is_drop")) else 0
        cont += 1 if _truthy(r.get("is_contested_ball")) else 0
    return {"charted_targets": n, "catchable": c, "drops": drops, "contested": cont,
            "catchable_rate": (c / n if n else None)}


# ----------------------------------------------------------------- box twin --
def _code(r):
    return int(r["season"]) * 100 + int(r["week"])


def _sum(rows, f):
    return sum((r.get(f) or 0) for r in rows)


def _croe(rows, pos):
    tgt, rec, air = _sum(rows, "targets"), _sum(rows, "receptions"), _sum(rows, "air_yards")
    a, b = XLINE[pos]
    adot = (air / tgt) if tgt > 0 else DEFAULT_ADOT
    return (rec - tgt * (a + b * adot)) / (tgt + K_CROE[pos]), tgt, rec, air


def box_features(hist, pos, season, week):
    """As-of box twin for one receiver before (season, week).

    hist: the player's weekly rows, dicts with season, week, targets, receptions,
    air_yards. Only rows strictly before the game and from season-1 onward count.
    """
    if pos not in XLINE:
        raise ValueError("position must be WR or TE")
    t = int(season) * 100 + int(week)
    prior = sorted((r for r in hist if _code(r) < t and int(r["season"]) >= int(season) - 1), key=_code)
    n_prior = len(prior)
    h4 = prior[-4:]
    c8, t8, r8, a8 = _croe(prior[-8:], pos)
    c16, t16, r16, a16 = _croe(prior[-16:], pos)
    heat = c8 - c16
    cr8 = (r8 + K_CR8[pos] * PI[pos]) / (t8 + K_CR8[pos])
    vol4 = (_sum(h4, "targets") / len(h4)) if h4 else 0.0
    if n_prior < MIN_PRIOR_GAMES:
        status = "NO_HISTORY"
    elif vol4 < MIN_VOL4:
        status = "LOW_VOLUME"
    else:
        status = "OK"
    lo, hi = HEAT_CUTS[pos]
    third = "cold" if heat <= lo else ("hot" if heat >= hi else "mid")
    ok = status == "OK"
    return {
        "status": status,
        "feature_max_week": (max(_code(r) for r in prior) if prior else None),
        "box": {
            "n_prior": n_prior, "vol4": vol4,
            "tgt8": t8, "rec8": r8, "air8": a8, "tgt16": t16, "rec16": r16, "air16": a16,
            "croe8": c8, "croe16": c16, "catch_heat": heat,
            "catch_heat_third": third if ok else None,
            "cr8": cr8, "profile_cold_catch": (cr8 < PROFILE_CUT[pos]) if ok else None,
        },
    }


def qb_change(announced_qb_id, prev_game_passer_id):
    """1 if the announced starter differs from the previous game's main passer, 0 if same, None if unknown."""
    if not announced_qb_id or not prev_game_passer_id:
        return None
    return int(announced_qb_id != prev_game_passer_id)


# -------------------------------------------------------------- shadow rows --
def notes_by_leg(state):
    """Notes keyed by the leg family they bear on. None when the player is not eligible."""
    if state.get("status") != "OK":
        return None
    box = state["box"]
    cold = box["catch_heat_third"] == "cold"
    hot = box["catch_heat_third"] == "hot"
    qc = (state.get("qb") or {}).get("qb_change")
    floor = ["FLOOR_QB_CHANGE"] if qc == 1 else (["FLOOR_QB_UNCONFIRMED"] if qc is None else [])
    return {
        "NO|rec_yards|0.90-0.95": (["CEIL_COLD_STREAK"] if cold else [])
                                  + (["CEIL_DEEP_PROFILE"] if box["profile_cold_catch"] else []),
        "NO|receptions|0.90-0.95": ["CEIL_COLD_STREAK"] if cold else [],
        "YES|top_rung|le0.45": ["BREAKOUT_HOT_STREAK_OVERRATED"] if hot else [],
        "YES|floor|ge0.90": floor,
    }


def leg_notes(state, market, side, p, rung=None):
    """Shadow notes for one leg. p is the consumer's own probability for the SIDE bought.

    market: 'rec_yards' or 'receptions'. Returns a list; never a number.
    """
    by = notes_by_leg(state)
    if by is None or market not in TOP_RUNG or p is None:
        return []
    side = str(side).upper()
    if side == "NO" and 0.90 <= p < 0.95:
        return list(by["NO|%s|0.90-0.95" % market])
    if side == "YES" and p <= 0.45 and rung is not None and float(rung) >= TOP_RUNG[market]:
        return list(by["YES|top_rung|le0.45"])
    if side == "YES" and p >= 0.90:
        return list(by["YES|floor|ge0.90"])
    return []


def kickoff_utc(gameday, gametime_et):
    """nflverse gameday + gametime (US Eastern wall clock) -> aware UTC datetime."""
    if _ET is None:
        raise RuntimeError("zoneinfo is required to convert Eastern kickoff times")
    local = datetime.strptime(gameday + " " + gametime_et, "%Y-%m-%d %H:%M").replace(tzinfo=_ET)
    return local.astimezone(timezone.utc)


def _iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def make_state_row(game, team, opp, player_id, player, pos, hist, generated_at,
                   text=None, charted=None, announced_qb_id=None, prev_passer=None):
    """One shadow row (player x upcoming game). Raises if the game has kicked off."""
    ko = kickoff_utc(game["gameday"], game["gametime"])
    gen = _parse_iso(generated_at) if isinstance(generated_at, str) else generated_at
    if ko <= gen:
        raise ValueError("game %s kicked off before generated_at" % game["game_id"])
    f = box_features(hist, pos, game["season"], game["week"])
    prev_passer = prev_passer or {}
    row = {
        "schema": SCHEMA_VERSION, "generated_at": _iso(gen), "promoted": PROMOTED, "sport": "NFL",
        "game_id": game["game_id"], "season": int(game["season"]), "week": int(game["week"]),
        "kickoff_utc": _iso(ko), "team": team, "opp": opp,
        "player_id": player_id, "player": player, "pos": pos,
        "status": f["status"], "tier": "charted" if (charted or {}).get("charted_targets") else "box_twin",
        "feature_max_week": f["feature_max_week"], "box": f["box"],
        "text": text,
        "charted": charted or {"catchable_rate": None, "charted_targets": 0, "src": None},
        "exp_catchable_tgts": (f["box"]["vol4"] * text["catchable_twin"]
                               if text and text.get("catchable_twin") is not None else None),
        "qb": {"prev_game_passer_id": prev_passer.get("id"), "prev_game_passer": prev_passer.get("name"),
               "announced_qb_id": announced_qb_id,
               "qb_change": qb_change(announced_qb_id, prev_passer.get("id"))},
        "advice": {"p_adjust": 0, "stake_adjust_usd": 0, "veto": False},
        "result": None,
    }
    row["notes_by_leg"] = notes_by_leg(row)
    validate_state_row(row)
    return row


def validate_state_row(row):
    """Invariants every consumer may rely on. Raises ValueError on the first breach."""
    if row.get("schema") != SCHEMA_VERSION:
        raise ValueError("schema")
    if row.get("promoted") is not False:
        raise ValueError("promoted must be False")
    adv = row.get("advice") or {}
    if adv.get("p_adjust") != 0 or adv.get("stake_adjust_usd") != 0 or adv.get("veto") is not False:
        raise ValueError("advice must be the zero advice in shadow mode")
    if row.get("sport") != "NFL" or row.get("pos") not in XLINE:
        raise ValueError("sport/pos")
    if row.get("status") not in STATUSES:
        raise ValueError("status")
    fm = row.get("feature_max_week")
    if fm is not None and fm >= int(row["season"]) * 100 + int(row["week"]):
        raise ValueError("look-ahead: feature_max_week is not before the game week")
    if _parse_iso(row["kickoff_utc"]) <= _parse_iso(row["generated_at"]):
        raise ValueError("row written after kickoff")
    if row["status"] != "OK" and row.get("notes_by_leg") is not None:
        raise ValueError("notes on an ineligible player")
    return True


# ------------------------------------------------------------------ loaders --
def _open(path):
    return gzip.open(path, "rt", newline="") if str(path).endswith(".gz") else open(path, newline="")


def _num(v, cast=float, default=0):
    try:
        return cast(float(v))
    except (TypeError, ValueError):
        return default


def load_weekly(paths):
    """nflverse weekly player rows (regular season). csv handles the quoted headshot_url."""
    rows = []
    for path in paths:
        with _open(path) as fh:
            for r in csv.DictReader(fh):
                if r.get("season_type") not in (None, "", "REG"):
                    continue
                rows.append({
                    "player_id": r["player_id"], "player": r.get("player_display_name") or r.get("player_name"),
                    "pos": r.get("position"), "season": _num(r["season"], int), "week": _num(r["week"], int),
                    "game_id": r.get("game_id"), "team": r.get("team") or r.get("recent_team"),
                    "targets": _num(r.get("targets"), int), "receptions": _num(r.get("receptions"), int),
                    "rec_yards": _num(r.get("receiving_yards"), int),
                    "air_yards": _num(r.get("receiving_air_yards"), int),
                    "attempts": _num(r.get("attempts"), int),
                })
    return rows


def load_games(path):
    out = []
    with _open(path) as fh:
        for r in csv.DictReader(fh):
            if r.get("game_type") != "REG":
                continue
            out.append({"game_id": r["game_id"], "season": _num(r["season"], int), "week": _num(r["week"], int),
                        "gameday": r["gameday"], "gametime": r["gametime"],
                        "away": r["away_team"], "home": r["home_team"],
                        "home_score": (None if r.get("home_score") in (None, "") else _num(r["home_score"], int)),
                        "away_qb_id": r.get("away_qb_id") or None, "home_qb_id": r.get("home_qb_id") or None})
    return out


def prev_passers(weekly):
    """{team: {'id','name','code'}} main passer of each team's latest game in the rows."""
    best = {}
    for r in weekly:
        if r["attempts"] <= 0:
            continue
        k = (r["team"], _code(r))
        if k not in best or r["attempts"] > best[k]["attempts"]:
            best[k] = r
    out = {}
    for (tm, code), r in best.items():
        if tm not in out or code > out[tm]["code"]:
            out[tm] = {"id": r["player_id"], "name": r["player"], "code": code}
    return out


def build_states(weekly, games, generated_at, week=None, plays=None, announced=None, recent_weeks=3):
    """Shadow rows for games that have not kicked off. announced: {team: qb_id} or None."""
    gen = _parse_iso(generated_at)
    by_player = {}
    for r in weekly:
        if r["pos"] in XLINE:
            by_player.setdefault(r["player_id"], []).append(r)
    passers = prev_passers(weekly)
    name_to_pid = {}
    for pid, h in by_player.items():
        last = max(h, key=_code)
        name_to_pid[(last["team"], short_name(last["player"]))] = pid
    rows = []
    for g in games:
        if g["home_score"] is not None or (week is not None and g["week"] != int(week)):
            continue
        if kickoff_utc(g["gameday"], g["gametime"]) <= gen:
            continue
        code = g["season"] * 100 + g["week"]
        prior_plays = [p for p in (plays or []) if p.get("wk") is not None and p["wk"] < g["week"]]
        tgt_plays = [p for p in prior_plays if p.get("r") is not None]
        lg = text_counts(tgt_plays)
        league = ((lg["clean"] + lg["hit"]) / lg["n"]) if lg["n"] else None
        for tm, opp in ((g["away"], g["home"]), (g["home"], g["away"])):
            team_counts = text_counts([p for p in tgt_plays if p["tm"] == tm])
            for pid, h in by_player.items():
                last = max(h, key=_code)
                if last["team"] != tm or last["season"] != g["season"] or last["week"] < g["week"] - recent_weeks:
                    continue
                recv = text_counts([p for p in tgt_plays if p["tm"] == tm
                                    and name_to_pid.get((tm, short_key(p["r"]))) == pid])
                text = text_state(recv, team_counts, league) if league is not None else None
                rows.append(make_state_row(
                    {"game_id": g["game_id"], "season": g["season"], "week": g["week"],
                     "gameday": g["gameday"], "gametime": g["gametime"]},
                    tm, opp, pid, last["player"], last["pos"],
                    [x for x in h if _code(x) < code], generated_at, text=text,
                    announced_qb_id=(announced or {}).get(tm), prev_passer=passers.get(tm)))
    return rows


# ------------------------------------------------------------ evaluation ----
def cell_stats(legs, cluster="wk"):
    """n, mean p, hit rate, gap, cluster-robust SE of the gap, Brier. legs: dicts with p, y."""
    n = len(legs)
    if n == 0:
        return None
    hit = sum(l["y"] for l in legs) / n
    p = sum(l["p"] for l in legs) / n
    groups = {}
    for l in legs:
        groups.setdefault(l.get(cluster), []).append(l["y"] - l["p"] - (hit - p))
    c = len(groups)
    se = (math.sqrt(sum(sum(v) ** 2 for v in groups.values()) * c / (c - 1)) / n) if c > 1 else None
    return {"n": n, "clusters": c, "p": p, "hit": hit, "gap": hit - p, "se": se,
            "brier": sum((l["y"] - l["p"]) ** 2 for l in legs) / n}


def contrast(legs, flag, cluster="wk"):
    """Residual (hit - rated) of flagged minus unflagged legs, cluster-robust SE and t."""
    hi = [l for l in legs if flag(l)]
    lo = [l for l in legs if not flag(l)]
    if len(hi) < 5 or len(lo) < 5:
        return None
    mh = sum(l["y"] - l["p"] for l in hi) / len(hi)
    mo = sum(l["y"] - l["p"] for l in lo) / len(lo)
    groups = {}
    for l in legs:
        v = (l["y"] - l["p"] - mh) / len(hi) if flag(l) else -(l["y"] - l["p"] - mo) / len(lo)
        groups[l.get(cluster)] = groups.get(l.get(cluster), 0.0) + v
    c = len(groups)
    se = math.sqrt(sum(v * v for v in groups.values()) * c / (c - 1))
    return {"flag": cell_stats(hi, cluster), "rest": cell_stats(lo, cluster),
            "diff": mh - mo, "se": se, "t": (mh - mo) / se if se > 0 else None}


# ---------------------------------------------------------------------- CLI --
def _write_jsonl(path, rows):
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("text")
    a.add_argument("--espn", required=True, help="glob of ESPN summary JSON files")
    a.add_argument("--out", required=True)
    b = sub.add_parser("build")
    b.add_argument("--weekly", nargs="+", required=True)
    b.add_argument("--games", required=True)
    b.add_argument("--season", type=int, required=True)
    b.add_argument("--out", required=True)
    c = sub.add_parser("shadow")
    c.add_argument("--weekly", nargs="+", required=True)
    c.add_argument("--games", required=True)
    c.add_argument("--plays")
    c.add_argument("--week", type=int)
    c.add_argument("--generated-at", required=True)
    c.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    if args.cmd == "text":
        rows = []
        for path in sorted(glob.glob(args.espn)):
            if path.endswith(".receipt.json"):
                continue
            with open(path) as fh:
                rows.extend(espn_plays(json.load(fh)))
        _write_jsonl(args.out, rows)
    elif args.cmd == "build":
        weekly = load_weekly(args.weekly)
        games = {g["game_id"]: g for g in load_games(args.games)}
        passer_by_game = {}
        for r in weekly:
            if r["attempts"] > 0:
                k = (r["game_id"], r["team"])
                if k not in passer_by_game or r["attempts"] > passer_by_game[k]["attempts"]:
                    passer_by_game[k] = r
        team_games = {}
        for (gid, tm), r in passer_by_game.items():
            team_games.setdefault(tm, []).append((_code(r), gid, r["player_id"]))
        prev = {}
        for tm, lst in team_games.items():
            lst.sort()
            for i in range(1, len(lst)):
                prev[(lst[i][1], tm)] = lst[i - 1][2]
        by_player = {}
        for r in weekly:
            if r["pos"] in XLINE:
                by_player.setdefault(r["player_id"], []).append(r)
        out = []
        for pid, h in by_player.items():
            for r in h:
                if r["season"] != args.season:
                    continue
                f = box_features(h, r["pos"], r["season"], r["week"])
                g = games.get(r["game_id"]) or {}
                starter = g.get("away_qb_id") if g.get("away") == r["team"] else g.get("home_qb_id")
                out.append({"player_id": pid, "player": r["player"], "pos": r["pos"], "season": r["season"],
                            "week": r["week"], "game_id": r["game_id"], "team": r["team"],
                            "status": f["status"], "feature_max_week": f["feature_max_week"], "box": f["box"],
                            "qb_change": qb_change(starter, prev.get((r["game_id"], r["team"]))),
                            "actual": {"targets": r["targets"], "receptions": r["receptions"],
                                       "rec_yards": r["rec_yards"]}})
        _write_jsonl(args.out, out)
    else:
        plays = None
        if args.plays:
            with open(args.plays) as fh:
                plays = [json.loads(x) for x in fh if x.strip()]
            plays = [p for p in plays if p.get("kind") == "pl"]
        rows = build_states(load_weekly(args.weekly), load_games(args.games), args.generated_at,
                            week=args.week, plays=plays)
        _write_jsonl(args.out, rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
