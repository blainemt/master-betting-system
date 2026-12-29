#!/usr/bin/env python3
"""CLA-228 prototype: NBA-01 rebound-chance conversion % (on-floor twin) shadow feed.

STATUS: NOT EXECUTED. Python is refused in the research runner, so every number in the
report came from the inline jq programs recorded in README.md. This module is a line-by-line
port of those programs. Run the tests first:

    python3 -m unittest test_reb_chance_conversion -v      (from this folder)

The tests assert equality with the jq outputs saved under tests/. Treat any failure as a
port bug in this file, not as a data change.

Shadow only. Nothing here gates, sizes or places a bet, opens a database, or touches a
production module. Every emitted row carries promoted=False, action="NONE",
leg_adjust_pp=0 and max_stake_change_usd=0.

Stages
  1. parse_espn_summary + count_on_floor   ESPN summary JSON -> on-floor seconds and rebound chances
  2. asof_features                         strictly-earlier windows -> conversion features
  3. ladder_p / binom_tail / rung_block    reference ladder (calibrated) and binomial ladder (not)
  4. build_shadow_rows                     one row per player on the slate (schema cla228.nba01.v1)
  5. match_row / leg_view                  per-leg view for the pre-bet audit and the builders
  6. miss_cause                            post-mortem split of a rebound miss
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

SCHEMA_VERSION = "cla228.nba01.v1"
FEATURE_SET = "nba01_rebound_chance_conversion"
NOTES = "shadow only; on-floor twin of tracking rebound chances; bcl is not a calibrated probability"
APPLIES_TO = ["nba_rebounds_yes_floor", "nba_rebounds_no_ceiling",
              "dabble_rebounds_over", "dabble_rebounds_under"]

WINDOW = 20            # games in the main window
SHORT_WINDOW = 5       # games in the recent window
MIN_GAMES = 8          # earlier games with box minutes > 0 needed before features are emitted
SHRINK_20 = 60.0       # prior weight (chances) on the as-of position mean
SHRINK_5 = 30.0        # prior weight (chances) on the player's own 20-game value
HOT_CUT = 0.061        # ln(conv_5 / conv_20) cut fixed in CLA-138 section 9.2
BCL_CUT = 0.90         # binomial-chance ladder disagreement cut (CLA-138 section 9.1)
ASK_CUT = 0.90         # both shadow flags apply only to legs quoted at 0.90 or more
MINUTES_GAP_CUT = -5.0  # production projected minutes minus window mean (context flag)
RUNG_MIN, RUNG_MAX = 2, 16
SLATE_OFFSET_S = 36000  # slate date = tip time minus 10 hours, UTC calendar date

KALSHI_TEAM = {"WSH": "WAS", "UTAH": "UTA", "NO": "NOP", "NY": "NYK", "GS": "GSW", "SA": "SAS"}
MONTHS = {"01": "JAN", "02": "FEB", "03": "MAR", "04": "APR", "05": "MAY", "06": "JUN",
          "07": "JUL", "08": "AUG", "09": "SEP", "10": "OCT", "11": "NOV", "12": "DEC"}
_DIA = {"č": "c", "ć": "c", "š": "s", "ž": "z", "ö": "o", "ó": "o", "ō": "o", "ü": "u", "ū": "u",
        "ú": "u", "é": "e", "è": "e", "ē": "e", "á": "a", "ā": "a", "í": "i", "ī": "i", "ñ": "n",
        "ņ": "n", "ģ": "g", "ķ": "k", "đ": "d"}
_ADMIN = re.compile("Technical|Ejection|Timeout|Challenge|Review|Delay|End Period|End Game|Flopping")
_SUFFIX_END = re.compile(" (jr|sr|ii|iii|iv)$")
_SUFFIX_ANY = re.compile(r"\b(jr|sr|ii|iii|iv)\b")
_TICKER = re.compile(r"^(?P<ser>[A-Z0-9]+)-(?P<gm>[0-9A-Z]+)-(?P<tm>[A-Z]{3})(?P<pl>[A-Z]+)(?P<j>[0-9]*)-(?P<k>[0-9]+)$")
_POS_SUFFIX = re.compile("(PG|SG|SF|PF)$")


# ----------------------------------------------------------------------------- small helpers

def jq_round(x: float) -> float:
    """jq `round`: half away from zero (Python's round() is banker's rounding)."""
    return math.floor(abs(x) + 0.5) * (1.0 if x >= 0 else -1.0)


def r4(x: float) -> float:
    return jq_round(x * 10000.0) / 10000.0


def r2(x: float) -> float:
    return jq_round(x * 100.0) / 100.0


def _clip(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else hi if x > hi else x


def _median(values: Sequence[float]) -> float:
    s = sorted(values)
    n = len(s)
    return s[(n - 1) // 2] if n % 2 == 1 else (s[n // 2 - 1] + s[n // 2]) / 2


def _ts(stamp: str) -> float:
    """'2026-12-27T20:30Z' (or with seconds) -> epoch seconds."""
    dt = datetime.strptime(stamp[0:16] + ":00Z", "%Y-%m-%dT%H:%M:%SZ")
    return dt.replace(tzinfo=timezone.utc).timestamp()


def slate_of(tip_utc: str) -> str:
    """Slate date of a tip time: UTC calendar date of (tip - 10 h)."""
    dt = datetime.fromtimestamp(_ts(tip_utc) - SLATE_OFFSET_S, tz=timezone.utc)
    return dt.strftime("%Y-%m-%d")


def _day_number(day: str) -> int:
    return datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).toordinal()


def load_jsonl(path: Any) -> List[dict]:
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


# ----------------------------------------------------------------------------- names and keys

def _ascii_lower(s: str) -> str:
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


def _dia0(name: str) -> str:
    s = _ascii_lower(name or "")
    return "".join(_DIA.get(c, c) for c in s)


def _toks(name: str) -> List[str]:
    s = re.sub("[^a-z ]", "", _dia0(name))
    s = _SUFFIX_END.sub("", s)
    return [t for t in s.split(" ") if t]


def kalshi_team(team: str) -> str:
    return KALSHI_TEAM.get(team, team)


def kalshi_tokens(team: str, name: str) -> List[str]:
    """Candidate Kalshi player tokens (team + initial + surname, no jersey number).

    Kalshi is not uniform on multi-word surnames ('da Silva' -> DASILVA, 'Konan Niederhauser'
    -> NIEDERHAUSER), so both spellings are returned when they differ. 284 of 294 real tokens
    in data/real_kalshi_combos.jsonl match one of them; the other ten carry a position suffix
    (handled in match_row).
    """
    t = _toks(name)
    if not t:
        return []
    k = kalshi_team(team)
    a = (k + t[0][0:1] + t[-1]).upper()
    b = (k + t[0][0:1] + "".join(t[1:])).upper()
    return sorted({a, b})


def dabble_norm(name: str) -> str:
    """Same result as norm() in research/dabble_tracking/build_dabble16_v2.py for ASCII names."""
    s = _dia0(name).replace("-", " ")
    s = re.sub("[^a-z ]", "", s)
    s = _SUFFIX_ANY.sub("", s)
    return " ".join(s.split())


def kalshi_game_code(slate_date: str, away: str, home: str) -> str:
    return slate_date[2:4] + MONTHS[slate_date[5:7]] + slate_date[8:10] + kalshi_team(away) + kalshi_team(home)


# ----------------------------------------------------------------------------- stage 1: on-floor chances

def period_end(period: int) -> float:
    return period * 720 if period <= 4 else 2880 + (period - 4) * 300


def _clock_seconds(display: str) -> float:
    if ":" in display:
        m, s = display.split(":")
        return float(m) * 60 + float(s)
    return float(display)


def _elapsed(period: int, display: str) -> float:
    c = _clock_seconds(display)
    if period <= 4:
        return (period - 1) * 720 + 720 - c
    return 2880 + (period - 5) * 300 + 300 - c


def _stat(stats: Sequence[str], idx: Optional[int]) -> float:
    if idx is None or idx >= len(stats):
        return 0.0
    try:
        return float(stats[idx])
    except (TypeError, ValueError):
        return 0.0


def parse_espn_summary(summary: dict) -> dict:
    """Reduce an ESPN NBA summary to the fields the counter needs."""
    comp = summary["header"]["competitions"][0]
    teams = [{"tid": c["team"]["id"], "a": c["team"]["abbreviation"]} for c in comp["competitors"]]
    box = []
    for grp in (summary.get("boxscore") or {}).get("players") or []:
        tid = grp["team"]["id"]
        st = grp["statistics"][0]
        names = st.get("names") or []
        idx = {n: names.index(n) for n in ("MIN", "REB", "OREB", "DREB") if n in names}
        for a in st.get("athletes") or []:
            stats = a.get("stats") or []
            ath = a.get("athlete") or {}
            box.append({
                "t": tid, "id": ath.get("id"), "n": ath.get("displayName"), "s": a.get("starter"),
                "min": _stat(stats, idx.get("MIN")),
                "reb": _stat(stats, idx.get("REB")), "oreb": _stat(stats, idx.get("OREB")),
                "dreb": _stat(stats, idx.get("DREB")),
                "pos": ((ath.get("position") or {}).get("abbreviation")),
            })
    ev = []
    for p in summary.get("plays") or []:
        text = (p.get("type") or {}).get("text") or ""
        period = p["period"]["number"]
        parts = p.get("participants") or []
        p0 = (parts[0].get("athlete") or {}).get("id") if len(parts) > 0 else None
        p1 = (parts[1].get("athlete") or {}).get("id") if len(parts) > 1 else None
        kind = 1 if text == "Substitution" else 2 if _ADMIN.search(text) else 0
        reb = 1 if text == "Defensive Rebound" else 2 if text == "Offensive Rebound" else 0
        ev.append({"el": _elapsed(period, p["clock"]["displayValue"]), "period": period,
                   "team": (p.get("team") or {}).get("id"), "kind": kind, "p0": p0, "p1": p1, "reb": reb})
    return {"id": summary["header"]["id"], "date": comp.get("date"), "teams": teams, "box": box, "ev": ev}


def count_on_floor(game: dict) -> List[dict]:
    """Seconds on floor and rebound chances per player for one parsed game.

    A defensive-rebound chance for an on-floor player is a player-credited defensive rebound
    by his team or an offensive rebound by the opponent; an offensive chance is the mirror.
    Team rebounds (no athlete) are not chances. Lineups: starters, then substitutions; at each
    new period the five are inferred from first appearances in that period, filled from the
    previous five (sorted by athlete id) where fewer than five are seen.
    """
    team_of = {b["id"]: b["t"] for b in game["box"]}
    on = {b["id"] for b in game["box"] if b["s"] is True}
    first: Dict[int, Dict[str, str]] = {}
    for e in game["ev"]:
        seen = first.setdefault(e["period"], {})
        if e["kind"] == 1:
            if e["p0"] is not None and e["p0"] not in seen:
                seen[e["p0"]] = "in"
            if e["p1"] is not None and e["p1"] not in seen:
                seen[e["p1"]] = "on"
        elif e["kind"] == 0:
            for key in ("p0", "p1"):
                if e[key] is not None and e[key] not in seen:
                    seen[e[key]] = "on"

    sec: Dict[str, float] = {}
    dc: Dict[str, int] = {}
    oc: Dict[str, int] = {}
    dr: Dict[str, int] = {}
    orb: Dict[str, int] = {}
    state = {"p": 1, "t": 0.0, "bad": 0, "nrb": 0, "trb": 0}

    def credit(dt: float) -> None:
        if dt > 0:
            for pid in on:
                sec[pid] = sec.get(pid, 0) + dt

    for e in game["ev"]:
        if e["period"] != state["p"]:
            credit(period_end(state["p"]) - state["t"])
            state["t"] = period_end(state["p"])
            seen = first.get(e["period"], {})
            prev = sorted(on)
            nxt = [pid for pid in sorted(seen) if seen[pid] == "on"]
            for team in [t["tid"] for t in game["teams"]]:
                have = len([pid for pid in nxt if team_of.get(pid) == team])
                if have < 5:
                    fill = [pid for pid in prev if team_of.get(pid) == team and pid not in seen]
                    nxt = nxt + fill[0:5 - have]
            on.clear()
            on.update(nxt)
            state["p"] = e["period"]
        credit(e["el"] - state["t"])
        if e["el"] > state["t"]:
            state["t"] = e["el"]
        if e["reb"] > 0 and e["p0"] is None:
            state["trb"] += 1
        if e["reb"] > 0 and e["p0"] is not None:
            defensive = e["reb"] == 1
            state["nrb"] += 1
            if e["p0"] not in on:
                state["bad"] += 1
            target = dr if defensive else orb
            target[e["p0"]] = target.get(e["p0"], 0) + 1
            for pid in on:
                same_team = team_of.get(pid) == e["team"]
                bucket = dc if same_team == defensive else oc
                bucket[pid] = bucket.get(pid, 0) + 1
        if e["kind"] == 1:
            if e["p1"] is not None:
                on.discard(e["p1"])
            if e["p0"] is not None:
                on.add(e["p0"])
    credit(period_end(state["p"]) - state["t"])

    abbr = {t["tid"]: t["a"] for t in game["teams"]}
    rows = []
    for b in game["box"]:
        if b["min"] > 0 or sec.get(b["id"], 0) > 0:
            rows.append({"g": game["id"], "id": b["id"], "n": b["n"], "t": abbr.get(b["t"]),
                         "st": b["s"], "bmin": b["min"], "sec": sec.get(b["id"], 0),
                         "dc": dc.get(b["id"], 0), "oc": oc.get(b["id"], 0),
                         "dr": dr.get(b["id"], 0), "orb": orb.get(b["id"], 0),
                         "bad": state["bad"], "nrb": state["nrb"], "trb": state["trb"]})
    return rows


def game_passes_checks(rows: Sequence[dict], box: Sequence[dict]) -> bool:
    """Daily guard from CLA-138 section 10.1: skip a game whose reconstruction disagrees with the box."""
    by_id = {b["id"]: b for b in box}
    played = [r for r in rows if r["bmin"] > 0]
    if not played:
        return False
    ok_min = sum(1 for r in played if abs(r["sec"] / 60.0 - r["bmin"]) <= 1.0) / len(played)
    ok_reb = sum(1 for r in played
                 if r["dr"] + r["orb"] == by_id.get(r["id"], {}).get("reb", r["dr"] + r["orb"])) / len(played)
    return ok_min >= 0.98 and ok_reb >= 0.98


def history_from_summary(summary: dict) -> List[dict]:
    """History rows (the hist228.jsonl layout) for one final game, or [] if the game fails the guard.

    UNVERIFIED on real files: the jq pipeline built hist228.jsonl from CLA-138 onfloor.jsonl joined
    to the CLA-067 box table. Field names (REB, OREB, DREB, athlete.position.abbreviation,
    competition date) were read from one real summary on 2026-12-27.
    """
    game = parse_espn_summary(summary)
    rows = count_on_floor(game)
    if not game_passes_checks(rows, game["box"]):
        return []
    by_id = {b["id"]: b for b in game["box"]}
    teams = [t["a"] for t in game["teams"]]
    day = slate_of(game["date"])
    out = []
    for r in rows:
        if r["sec"] <= 0:
            continue
        b = by_id[r["id"]]
        out.append({"g": r["g"], "d": day, "id": r["id"], "n": r["n"], "t": r["t"],
                    "opp": next((a for a in teams if a != r["t"]), None), "pos": b["pos"], "s": b["s"],
                    "min": b["min"], "reb": b["reb"], "dr": b["dreb"], "orb": b["oreb"],
                    "sec": r["sec"], "dc": r["dc"], "oc": r["oc"]})
    return out


# ----------------------------------------------------------------------------- stage 2: as-of features

def history_before(hist_rows: Iterable[dict], slate_date: str) -> Dict[str, List[dict]]:
    """Player id -> rows with game date strictly before the slate date, oldest first."""
    out: Dict[str, List[dict]] = {}
    for r in hist_rows:
        if r["d"] < slate_date:
            out.setdefault(r["id"], []).append(r)
    for rows in out.values():
        rows.sort(key=lambda r: r["d"])
    return out


def position_means(hist_rows: Iterable[dict], slate_date: str) -> Dict[str, dict]:
    """Expanding league means by position over rows strictly before the slate date."""
    acc: Dict[str, List[float]] = {}
    for r in hist_rows:
        if r["d"] < slate_date:
            a = acc.setdefault(r["pos"], [0.0, 0.0, 0.0])
            a[0] += r["dr"] + r["orb"]
            a[1] += r["dc"] + r["oc"]
            a[2] += r["sec"]
    return {pos: {"conv": a[0] / a[1], "ch36": a[1] / a[2] * 2160.0} for pos, a in acc.items()}


def asof_features(history: Sequence[dict], pos_mean: dict) -> Optional[dict]:
    """history: the player's rows before the prediction time, oldest first.

    Box windows (rebounds, minutes, starts) use games with box minutes > 0; chance windows use
    every row with on-floor seconds. This split reproduces the CLA-138 panel exactly.
    """
    hp = [g for g in history if g["min"] > 0]
    if len(hp) < MIN_GAMES:
        return None
    a = hp[-WINDOW:]
    c = list(history[-WINDOW:])
    b = list(history[-SHORT_WINDOW:])
    wr = [g["reb"] for g in a]
    pmin = sum(g["min"] for g in a) / len(a)
    last3 = hp[-3:]
    l3 = sum(g["min"] for g in last3) / len(last3)
    sr = sum(1 if g.get("s") else 0 for g in a) / len(a)
    ch20 = sum(g["dc"] + g["oc"] for g in c)
    rb20 = sum(g["dr"] + g["orb"] for g in c)
    sec20 = sum(g["sec"] for g in c)
    ch5 = sum(g["dc"] + g["oc"] for g in b)
    rb5 = sum(g["dr"] + g["orb"] for g in b)
    sec5 = sum(g["sec"] for g in b)
    c20s = (rb20 + SHRINK_20 * pos_mean["conv"]) / (ch20 + SHRINK_20)
    c5s = (rb5 + SHRINK_5 * c20s) / (ch5 + SHRINK_5)
    return {
        "n_games": len(hp), "last": history[-1]["d"], "wr": wr,
        "mu0": sum(wr) / len(wr), "md": _median(wr), "pmin": pmin, "l3": l3, "sr": sr,
        "c20s": c20s, "c5s": c5s,
        "ch36_20": ch20 / sec20 * 2160.0, "ch36_5": ch5 / sec5 * 2160.0,
        "conv_vs_pos": math.log(c20s / pos_mean["conv"]), "conv_hot": math.log(c5s / c20s),
        "oreb_share": sum(g["orb"] for g in c) / (rb20 + 0.001),
        "N": int(jq_round(pmin * pos_mean["ch36"] / 36.0)),
    }


# ----------------------------------------------------------------------------- stage 3: ladders

def binom_tail(n: int, p: float, k: int) -> float:
    """P(Binomial(n, p) >= k), same recursion as the jq program."""
    term, below = (1.0 - p) ** n, 0.0
    for j in range(k):
        below += term
        term = term * (n - j) / (j + 1) * p / (1.0 - p)
    return 1.0 - below


def region(f: dict, k: int) -> Optional[str]:
    """'floor' if the rung is at or under the window median, 'ceil' if 2 to 9 over the window mean."""
    if k <= f["md"]:
        return "floor"
    if f["mu0"] + 2 <= k <= f["mu0"] + 9:
        return "ceil"
    return None


def ladder_p(f: dict, pos: Optional[str], k: int, w: Sequence[float]) -> float:
    """Reference P(rebounds >= k): the CLA-138 base ladder (no conversion feature in it)."""
    mu0 = f["mu0"]
    z = (k - 0.5 - mu0) / math.sqrt(mu0 + 1.0)
    fr = sum(1 for v in f["wr"] if v >= k)
    nw = len(f["wr"])
    freq = _clip(math.log((fr + 0.5) / (nw - fr + 0.5)), -4.0, 4.0)
    x = [1.0, z, z * z, math.log(mu0 + 1.0) - 1.8, freq,
         math.log((f["l3"] + 1.0) / (f["pmin"] + 1.0)), 1.0 if pos == "C" else 0.0, f["sr"]]
    s = 0.0
    for wj, xj in zip(w, x):
        s += wj * xj
    return 1.0 / (1.0 + math.exp(-s))


def rung_probs(f: dict, pos: Optional[str], weights: dict) -> List[dict]:
    """Full-precision rung rows (used by the tests and by rung_block)."""
    out = []
    for k in range(RUNG_MIN, RUNG_MAX + 1):
        rg = region(f, k)
        out.append({"k": k, "region": rg,
                    "p_ref_yes": None if rg is None else ladder_p(f, pos, k, weights[rg]),
                    "bcl_yes": _clip(binom_tail(f["N"], f["c20s"], k), 0.002, 0.998)})
    return out


def rung_block(f: dict, pos: Optional[str], weights: dict, pmf: Optional[Sequence[float]]) -> List[dict]:
    out = []
    for r in rung_probs(f, pos, weights):
        p, pb, k = r["p_ref_yes"], r["bcl_yes"], r["k"]
        out.append({"k": k, "kalshi_rung": k % 2 == 0, "region": r["region"],
                    "p_ref_yes": None if p is None else r4(p),
                    "p_ref_no": None if p is None else r4(1.0 - p),
                    "bcl_yes": r4(pb), "bcl_no": r4(1.0 - pb),
                    "prod_p_yes": None if pmf is None else r4(1.0 - sum(pmf[0:k]))})
    return out


# ----------------------------------------------------------------------------- stage 4: shadow rows

def load_slate(predictions: dict, scoreboards: Sequence[dict], slate_date: str,
               hist_rows: Sequence[dict]) -> dict:
    """Normalise data/predictions/nba_<date>.json and ESPN scoreboards into the slate input.

    scoreboards: the slate date's scoreboard plus the previous seven days (used to count team
    games that have no summary on disk).
    """
    on_disk = {r["g"] for r in hist_rows}
    events: Dict[str, dict] = {}
    for sb in scoreboards:
        for e in sb.get("events") or []:
            if e["id"] in events:
                continue
            comps = e["competitions"][0]["competitors"]
            events[e["id"]] = {"tip": e["date"], "sd": slate_of(e["date"]),
                               "teams": [{"a": c["team"]["abbreviation"], "ha": c["homeAway"]} for c in comps]}
    missing: Dict[str, List[str]] = {}
    slate_events: Dict[str, dict] = {}
    for eid in sorted(events):
        e = events[eid]
        if e["sd"] < slate_date and eid not in on_disk:
            for t in e["teams"]:
                missing.setdefault(t["a"], []).append(e["sd"])
        if e["sd"] == slate_date:
            slate_events[eid] = {
                "tip_utc": e["tip"],
                "home": next((t["a"] for t in e["teams"] if t["ha"] == "home"), None),
                "away": next((t["a"] for t in e["teams"] if t["ha"] == "away"), None)}
    players = []
    for key in sorted(predictions.get("players") or {}):
        v = predictions["players"][key]
        mins = v.get("projected_minutes_adjusted")
        if mins is None:
            mins = v.get("projected_minutes")
        players.append({"pred_key": key, "athlete_id": v.get("athlete_id"), "display": v.get("display"),
                        "team": v.get("team"), "event_id": v.get("event_id"),
                        "game_tip_utc": v.get("game_tip_utc"), "injury_status": v.get("injury_status"),
                        "projected_minutes": mins,
                        "reb_pmf": ((v.get("markets") or {}).get("player_rebounds") or {}).get("pmf")})
    return {"slate_date": slate_date, "events": slate_events, "team_missing_dates": missing,
            "players": players}


def build_shadow_rows(slate: dict, hist_rows: Sequence[dict], weights: dict, generated_at_utc: str,
                      pos_means: Optional[dict] = None, now_ts: Optional[float] = None) -> List[dict]:
    """One row per player whose game is on the slate and has not tipped (when now_ts is given)."""
    slate_date = slate["slate_date"]
    by_player = history_before(hist_rows, slate_date)
    pm = pos_means if pos_means is not None else position_means(hist_rows, slate_date)
    rows = []
    for v in slate["players"]:
        e = slate["events"].get(v["event_id"])
        if e is None:
            continue
        if now_ts is not None and _ts(v["game_tip_utc"]) <= now_ts:
            continue
        team = v["team"]
        home_away = "home" if e.get("home") == team else "away" if e.get("away") == team else None
        opponent = e.get("away") if home_away == "home" else e.get("home") if home_away == "away" else None
        ak, hk = kalshi_team(e["away"]), kalshi_team(e["home"])
        h = by_player.get(v["athlete_id"], [])
        hn = len([g for g in h if g["min"] > 0])
        miss = list(slate.get("team_missing_dates", {}).get(team, []))
        if len(h) == 0:
            status = "NO_HISTORY"
        elif hn < MIN_GAMES:
            status = "HISTORY_LT_8"
        elif len(miss) > 0:
            status = "STALE_HISTORY"
        else:
            status = "OK"
        pos = h[-1]["pos"] if h else None
        f = asof_features(h, pm[pos]) if hn >= MIN_GAMES else None
        pmf = v.get("reb_pmf")
        pmn = v.get("projected_minutes")
        rungs = rung_block(f, pos, weights, pmf) if f is not None else []
        floor90 = [r["k"] for r in rungs if r["region"] == "floor" and r["p_ref_yes"] >= 0.90]
        floor95 = [r["k"] for r in rungs if r["region"] == "floor" and r["p_ref_yes"] >= 0.95]
        ceil90 = [r["k"] for r in rungs if r["region"] == "ceil" and r["p_ref_no"] >= 0.90]
        ceil95 = [r["k"] for r in rungs if r["region"] == "ceil" and r["p_ref_no"] >= 0.95]
        flags = []
        if f is not None and f["conv_hot"] >= HOT_CUT:
            flags.append("REB_CONV_HOT")
        if len(miss) > 0:
            flags.append("REB_HISTORY_STALE")
        if f is not None and pmn is not None and (pmn - f["pmin"]) <= MINUTES_GAP_CUT:
            flags.append("REB_MINUTES_BELOW_WINDOW")
        features = None
        if f is not None:
            features = {
                "reb_conv_20": r4(f["c20s"]), "reb_conv_5": r4(f["c5s"]),
                "reb_ch36_20": r2(f["ch36_20"]), "reb_ch36_5": r2(f["ch36_5"]),
                "conv_vs_pos": r4(f["conv_vs_pos"]), "conv_hot": r4(f["conv_hot"]),
                "oreb_share": r4(f["oreb_share"]), "exp_chances": f["N"],
                "pmin_20": r2(f["pmin"]), "min_l3": r2(f["l3"]), "start_share_20": r4(f["sr"]),
                "reb_mean_20": r2(f["mu0"]), "reb_median_20": f["md"],
                "pos_conv": r4(pm[pos]["conv"]), "pos_ch36": r2(pm[pos]["ch36"]),
            }
        rows.append({
            "schema_version": SCHEMA_VERSION, "feature_set": FEATURE_SET, "mode": "shadow",
            "generated_at_utc": generated_at_utc, "sport": "NBA", "slate_date": slate_date,
            "espn_event_id": v["event_id"], "tip_utc": v["game_tip_utc"],
            "kalshi_game_code": kalshi_game_code(slate_date, e["away"], e["home"]),
            "kalshi_teams": ak + hk, "team": team, "team_kalshi": kalshi_team(team),
            "opponent": opponent, "home_away": home_away, "athlete_id": v["athlete_id"],
            "player_name": v["display"], "player_norm": dabble_norm(v["display"]),
            "pred_key": v["pred_key"], "kalshi_player_tokens": kalshi_tokens(team, v["display"]),
            "position": pos, "injury_status": v.get("injury_status"), "prod_projected_minutes": pmn,
            "status": status, "ladder_fit_through": weights.get("fit_through"),
            "history": {
                "n_games": hn, "n_onfloor_games": len(h),
                "last_game_date": h[-1]["d"] if h else None,
                "days_since_last_game": (_day_number(slate_date) - _day_number(h[-1]["d"])) if h else None,
                "team_games_not_on_disk": len(miss), "team_missing_dates": miss},
            "features": features, "rungs": rungs,
            "ref_floor_k90": max(floor90) if floor90 else None,
            "ref_floor_k95": max(floor95) if floor95 else None,
            "ref_ceiling_k90": min(ceil90) if ceil90 else None,
            "ref_ceiling_k95": min(ceil95) if ceil95 else None,
            "flags": flags, "applies_to": list(APPLIES_TO),
            "promoted": False, "action": "NONE", "leg_adjust_pp": 0, "max_stake_change_usd": 0,
            "notes": NOTES,
        })
    return rows


# ----------------------------------------------------------------------------- stage 5: per-leg view

def parse_ticker(ticker: str) -> Optional[dict]:
    m = _TICKER.match(ticker or "")
    if not m:
        return None
    return {"series": m.group("ser"), "game_code": m.group("gm"), "team": m.group("tm"),
            "player": m.group("pl"), "rung": int(m.group("k")),
            "is_prot": m.group("ser").endswith("PROT")}


def match_row(rows: Sequence[dict], ticker: str) -> Optional[dict]:
    """Find the shadow row for a Kalshi rebounds ticker. Returns None unless exactly one row matches."""
    t = parse_ticker(ticker)
    if t is None:
        return None
    wanted = [t["team"] + t["player"]]
    stripped = _POS_SUFFIX.sub("", t["player"])
    for tokens in wanted, [t["team"] + stripped]:
        hits = [r for r in rows if r["kalshi_game_code"] == t["game_code"]
                and any(tok in r["kalshi_player_tokens"] for tok in tokens)]
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            return None
    return None


def leg_view(row: dict, side: str, rung: int, ask: float) -> dict:
    """What the pre-bet audit and the builders record for one leg. Never changes a leg."""
    g = next((r for r in row.get("rungs") or [] if r["k"] == rung), None)
    yes = side == "yes"
    p_ref = None if g is None else (g["p_ref_yes"] if yes else g["p_ref_no"])
    bcl = None if g is None else (g["bcl_yes"] if yes else g["bcl_no"])
    prod = None
    if g is not None and g.get("prod_p_yes") is not None:
        prod = g["prod_p_yes"] if yes else r4(1.0 - g["prod_p_yes"])
    feats = row.get("features")
    disagree = bcl is not None and ask >= ASK_CUT and bcl < BCL_CUT
    hot = feats is not None and yes and ask >= ASK_CUT and feats["conv_hot"] >= HOT_CUT
    return {"athlete_id": row["athlete_id"], "side": side, "rung": rung, "ask": ask,
            "row_status": row["status"], "p_ref_side": p_ref, "bcl_p_side": bcl, "prod_p_side": prod,
            "bcl_disagree": disagree, "conv_hot_top": hot,
            "shadow_audit_status": "UNVERIFIED" if bcl is None else "FLAG" if disagree else "PASS",
            "action": "NONE"}


# ----------------------------------------------------------------------------- stage 6: post-mortem

def miss_cause(f: dict, sec: float, chances: float, reb: float) -> dict:
    """Exact split of realised minus expected rebounds into minutes, chance volume and conversion."""
    se = f["pmin"] * 60.0
    re_ = f["ch36_20"] / 2160.0
    ce = f["c20s"]
    ra = chances / sec if sec > 0 else 0.0
    ca = reb / chances if chances > 0 else 0.0
    parts = {"minutes": (sec - se) * re_ * ce,
             "chance_volume": sec * (ra - re_) * ce,
             "conversion": sec * ra * (ca - ce)}
    gap = reb - se * re_ * ce
    lead = (min if gap < 0 else max)(parts, key=parts.get)
    out = {"gap": gap, "lead_cause": lead}
    out.update(parts)
    return out


# ----------------------------------------------------------------------------- command line

def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CLA-228 rebound-chance conversion shadow feed (shadow only)")
    ap.add_argument("--hist", required=True, help="history JSONL (hist228.jsonl layout)")
    ap.add_argument("--weights", required=True, help="ladder_weights.json")
    ap.add_argument("--predictions", required=True, help="data/predictions/nba_<date>.json")
    ap.add_argument("--scoreboards", nargs="+", required=True, help="ESPN scoreboard JSON files, slate date last")
    ap.add_argument("--slate", required=True, help="slate date, YYYY-MM-DD")
    ap.add_argument("--out", required=True, help="output JSONL (must sit outside every production read path)")
    args = ap.parse_args(argv)

    hist = load_jsonl(args.hist)
    weights = json.loads(Path(args.weights).read_text(encoding="utf-8"))
    predictions = json.loads(Path(args.predictions).read_text(encoding="utf-8"))
    boards = [json.loads(Path(p).read_text(encoding="utf-8")) for p in args.scoreboards]
    now = datetime.now(tz=timezone.utc)
    slate = load_slate(predictions, boards, args.slate, hist)
    rows = build_shadow_rows(slate, hist, weights, now.strftime("%Y-%m-%dT%H:%M:%SZ"), now_ts=now.timestamp())
    with open(args.out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("rows written:", len(rows), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
