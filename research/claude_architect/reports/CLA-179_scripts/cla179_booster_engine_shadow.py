#!/usr/bin/env python3
"""CLA-179 shadow booster engine (prototype).

NOT EXECUTED: the research runner refuses Python, so this file has never been run.
The executed reference is the set of jq programs in README.md beside this file.
Before anyone relies on it, it must reproduce their golden values on
wf_plc.jsonl: 3,179 legs, 1,359 vetted, vetted hit 0.9330, complement hit 0.9176.

Read-only. Inputs are JSONL files; it opens no database, sends no order or RFQ,
and writes only the shadow file named on the command line.

    python3 cla179_booster_engine_shadow.py score  graded.jsonl candidates.jsonl out.jsonl
    python3 cla179_booster_engine_shadow.py replay graded.jsonl

graded.jsonl     one row per settled leg: sp, ser, sd, d (slate date), a (ask), y (0/1)
candidates.jsonl one row per quoted leg today: ticker, side, sport, series, game,
                 player, ask, bid, slate_date, and optionally twin_mid, tail_p0,
                 tail_margin, role (dict with a36, r36, ta36, mp, pos), rung
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional

# ---- thresholds (report section 3.2)
ASK_MIN, ASK_MAX = 0.90, 0.96
MAX_WIDTH = 0.05
VET_MIN_LEGS = 60
VET_MIN_DATES = 4
VET_MIN_BIAS = -0.015
PROT_FALLBACK_PREMIUM = 0.03
ROLE_LOCK_REQUIRED_FROM = 0.95
TAIL_MIN_P0 = 0.93
BLUEPRINT_CLASSES = {"A", "C", "D", "E", "G"}
NCAAB_NAMES = {"ncaab", "cbb", "ncaam"}

_PROP_HINT = re.compile(r"(PTS|REB|AST|3PT|PRA|STL|BLK|STOCK|2D|3D|GOAL|SOG|YDS|REC|TD|INT)")


def classify(series: str, side: str) -> str:
    """Class letter: A *PROT YES prop, B standard YES prop, C prop NO, D/E total
    YES/NO, F/G spread YES/NO, H moneyline or period winner."""
    s = series.upper()
    yes = side.lower() == "yes"
    if "PROT" in s:
        return "A" if yes else "C"
    if "TOTAL" in s:
        return "D" if yes else "E"
    if "SPREAD" in s or "WINMARGIN" in s:
        return "F" if yes else "G"
    if _PROP_HINT.search(s):
        return "B" if yes else "C"
    return "H"


class CellState:
    """Per class x sport record of graded 90c+ legs dated strictly before today."""

    def __init__(self) -> None:
        self.n: Dict[str, int] = defaultdict(int)
        self.s: Dict[str, float] = defaultdict(float)
        self.dates: Dict[str, set] = defaultdict(set)

    def add(self, cell: str, slate_date: str, ask: float, y: int) -> None:
        self.n[cell] += 1
        self.s[cell] += y - ask
        self.dates[cell].add(slate_date)

    def view(self, cell: str) -> Dict[str, Any]:
        n = self.n.get(cell, 0)
        return {"cell_n": n,
                "cell_dates": len(self.dates.get(cell, ())),
                "cell_bias": (self.s[cell] / n) if n else None}


def is_vetted(cls: str, sport: str, st: Dict[str, Any]) -> bool:
    return (cls in BLUEPRINT_CLASSES and sport.lower() not in NCAAB_NAMES
            and st["cell_n"] >= VET_MIN_LEGS and st["cell_dates"] >= VET_MIN_DATES
            and st["cell_bias"] is not None and st["cell_bias"] >= VET_MIN_BIAS)


def nba_role_class(market: str, rung: float, role: Optional[Dict[str, Any]]) -> str:
    """CLA-074 role class from the previous 20 games: A safe, B tight, C none, U unknown."""
    if not role:
        return "U"
    t = rung
    if market == "assists":
        a36 = role["a36"]
        if a36 <= 2.5:
            return "A" if t >= 6 else "B" if t >= 4 else "C"
        if a36 <= 5:
            return "A" if t >= 8 else "C"
        return "C"
    if market == "rebounds":
        r36, pos = role["r36"], role.get("pos")
        if pos != "C" and r36 <= 4.5:
            return "A" if t >= 8 else "B" if t >= 6 else "C"
        if pos == "G" and r36 <= 7:
            return "A" if t >= 8 else "C"
        if pos == "F" and r36 <= 7:
            return "A" if t >= 12 else "B" if t >= 10 else "C"
        return "C"
    if market == "threes":
        ta36 = role["ta36"]
        if ta36 <= 0.5:
            return "A"
        if ta36 <= 2.5:
            return "A" if t >= 3 else "B" if t >= 2 else "C"
        if ta36 <= 5.5:
            return "A" if t >= 5 else "B" if t >= 4 else "C"
        return "C"
    mp = role["mp"]  # points
    if mp <= 8:
        return "A" if t >= 20 else "B" if t >= 15 else "C"
    if mp <= 14:
        return "A" if t >= 25 else "B" if t >= 20 else "C"
    if mp <= 20:
        return "A" if t >= 30 else "C"
    return "C"


def _market_of(series: str) -> str:
    s = series.upper().replace("PROT", "")
    if s.endswith("AST"):
        return "assists"
    if s.endswith("REB"):
        return "rebounds"
    if s.endswith("3PT"):
        return "threes"
    return "points"


def score_leg(leg: Dict[str, Any], state: CellState, build_ts: str) -> Dict[str, Any]:
    sport = str(leg.get("sport", "")).lower()
    series = str(leg.get("series", ""))
    side = str(leg.get("side", "")).lower()
    ask, bid = leg.get("ask"), leg.get("bid")
    cls = classify(series, side)
    cell = f"{cls}|{sport}"
    st = state.view(cell)
    vetted = is_vetted(cls, sport, st)
    width = (ask - bid) if (ask is not None and bid is not None) else None

    twin_mid = leg.get("twin_mid")
    if cls == "A":
        p_leg = twin_mid if twin_mid is not None else (ask - PROT_FALLBACK_PREMIUM if ask is not None else None)
    else:
        p_leg = ((ask + bid) / 2) if (ask is not None and bid is not None) else ask

    role_class = None
    role_lock = None
    if sport == "nba" and cls == "C":
        role_class = nba_role_class(_market_of(series), float(leg.get("rung") or 0), leg.get("role"))
        role_lock = role_class in ("A", "B")

    reasons: List[str] = []
    if ask is None or not (ASK_MIN <= ask <= ASK_MAX):
        reasons.append("ask_band")
    if width is None or width > MAX_WIDTH:
        reasons.append("wide_quote")
    if sport in NCAAB_NAMES:
        reasons.append("ncaab_on_kalshi")
    if not vetted:
        reasons.append("cell_not_vetted")
    if cls == "A" and (p_leg is None or p_leg < 0.90):
        reasons.append("prot_premium_only")
    if cls == "B":
        reasons.append("yes_prop_needs_prot")
    if (sport == "nba" and cls == "C" and ask is not None
            and ask >= ROLE_LOCK_REQUIRED_FROM and not role_lock):
        reasons.append("no_role_lock_95")
    if cls in ("D", "E", "G"):
        p0 = leg.get("tail_p0")
        if p0 is None or p0 < TAIL_MIN_P0:
            reasons.append("tail_base_rate")

    return {
        "build_ts": build_ts, "slate_date": leg.get("slate_date"),
        "ticker": leg.get("ticker"), "side": side, "sport": sport, "series": series,
        "game": leg.get("game"), "player": leg.get("player"),
        "ask": ask, "bid": bid, "width": width,
        "cls": cls, "cell": cell, **st, "vetted": vetted,
        "twin_ticker": leg.get("twin_ticker"), "twin_mid": twin_mid, "p_leg": p_leg,
        "role_lock": role_lock, "role_class": role_class,
        "tail_margin": leg.get("tail_margin"), "tail_p0": leg.get("tail_p0"),
        "same_game_k": None, "same_player_k": None,
        "shadow_admit": not reasons, "reasons": reasons,
        "placed_live": bool(leg.get("placed_live", False)),
        "result": None, "graded_ts": None,
    }


def assemble_shadow_ticket(rows: Iterable[Dict[str, Any]], max_legs: int) -> List[Dict[str, Any]]:
    """One leg per game and per player, highest p_leg first. A ceiling rung that is at
    its exposure cap must be skipped by the caller (pass it with shadow_admit False);
    the next player is taken, never a tighter rung of the same player."""
    chosen: List[Dict[str, Any]] = []
    games, players = set(), set()
    for r in sorted((r for r in rows if r["shadow_admit"]), key=lambda r: -(r["p_leg"] or 0)):
        if r["game"] in games or (r["player"] and r["player"] in players):
            continue
        games.add(r["game"])
        if r["player"]:
            players.add(r["player"])
        chosen.append(dict(r, same_game_k=1, same_player_k=1))
        if len(chosen) >= max_legs:
            break
    return chosen


def _read_jsonl(path: str) -> List[Dict[str, Any]]:
    out = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def load_state(graded: List[Dict[str, Any]], before: Optional[str] = None) -> CellState:
    st = CellState()
    for r in graded:
        a, y, d = r.get("a"), r.get("y"), r.get("d")
        if a is None or y not in (0, 1) or not (0.90 <= a < 1) or d is None:
            continue
        if before is not None and d >= before:
            continue
        st.add(f"{classify(r['ser'], r['sd'])}|{str(r['sp']).lower()}", d, a, y)
    return st


def replay(graded: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Walk-forward replay: score each slate against earlier slates only."""
    rows = [r for r in graded if r.get("a") is not None and r.get("y") in (0, 1) and 0.90 <= r["a"] < 1]
    rows.sort(key=lambda r: r["d"])
    st = CellState()
    tally = {True: [0, 0, 0.0], False: [0, 0, 0.0]}
    i = 0
    while i < len(rows):
        j = i
        while j < len(rows) and rows[j]["d"] == rows[i]["d"]:
            j += 1
        day = rows[i:j]
        for r in day:
            cls = classify(r["ser"], r["sd"])
            sport = str(r["sp"]).lower()
            v = is_vetted(cls, sport, st.view(f"{cls}|{sport}"))
            tally[v][0] += 1
            tally[v][1] += r["y"]
            tally[v][2] += r["a"]
        for r in day:
            st.add(f"{classify(r['ser'], r['sd'])}|{str(r['sp']).lower()}", r["d"], r["a"], r["y"])
        i = j
    return {("vetted" if k else "complement"): {"n": n, "hit": (h / n if n else None), "ask": (a / n if n else None)}
            for k, (n, h, a) in tally.items()}


def main(argv: List[str]) -> int:
    if len(argv) >= 3 and argv[1] == "replay":
        print(json.dumps(replay(_read_jsonl(argv[2])), indent=2))
        return 0
    if len(argv) >= 5 and argv[1] == "score":
        cands = _read_jsonl(argv[3])
        today = min((c.get("slate_date") for c in cands if c.get("slate_date")), default=None)
        state = load_state(_read_jsonl(argv[2]), before=today)
        ts = datetime.now().astimezone().isoformat(timespec="seconds")
        with open(argv[4], "a") as out:
            for c in cands:
                out.write(json.dumps(score_leg(c, state, ts)) + "\n")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
