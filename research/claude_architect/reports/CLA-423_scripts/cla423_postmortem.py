"""CLA-423 NBA-07 post-mortem and pre-bet lint prototype (research / shadow only).

NOT EXECUTED: python3 needed approval in the runner that wrote this file. Every
number in the report came from the inline jq programs in README.md; this port
uses the same definitions and must be checked against the golden values in
README.md before anyone relies on it.

It never places bets, sends RFQs, opens SQLite files or edits production code.
Shadow output schema: cla423.nba07.pm.v1 (one JSON object per leg).
"""
from __future__ import annotations

import json
import math
import re
import sys
from dataclasses import dataclass, asdict
from typing import Iterable

SCHEMA = "cla423.nba07.pm.v1"
KALSHI_TO_ESPN = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH"}
MONTHS = {m: f"{i:02d}" for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
SUFFIX = re.compile(r"^(JR|SR|II|III|IV|V)\.?$")

# Gate thresholds (shadow). Cut points come from CLA-329's box panel, not from
# the placed legs, but they were chosen on the same season: treat as in-sample.
Z_FLOOR_GATE = 1.5        # YES points floor needs cushion >= 1.5 SD to pass
MIN_HISTORY = 8           # games before the slate
MINUTES_LOST = 0.75       # post-mortem: minutes < 0.75 x last-20 mean
VOLUME_LOST = 0.75        # post-mortem: FGA < 0.75 x last-20 mean
DABBLE_WRONG_SIDE = 0.0   # Dabble "more" leg with last-20 mean below the line


def name_token(name: str) -> str:
    """ESPN display name -> regex token (non-ASCII letters become '.')."""
    s = "".join(ch if ord(ch) <= 127 else "." for ch in name).upper()
    parts = [p for p in s.split(" ") if p and not SUFFIX.match(p)]
    if not parts:
        return ""
    return parts[0][:1] + re.sub(r"[^A-Z.]", "", "".join(parts[1:]))


def parse_ticker(ticker: str) -> dict:
    """KXNBAPTSPROT-26DEC26MEMLAC-LACBINGRAM7-10 -> slate date, team, token, rung."""
    series, game, player, rung = ticker.split("-")[:4]
    dc = game[:7]
    date = f"20{dc[:2]}-{MONTHS[dc[2:5]]}-{dc[5:7]}"
    kteam = player[:3]
    return {
        "series": series,
        "slate_date": date,
        "team": KALSHI_TO_ESPN.get(kteam, kteam),
        "token": re.sub(r"[0-9]+$", "", player[3:]),
        "rung": float(rung),
        "family": "3pt" if series.startswith("KXNBA3PT") else "pts",
        "protected": series.endswith("PROT"),
    }


def _mean(xs):
    return sum(xs) / len(xs) if xs else None


def _sd(xs):
    if len(xs) < 2:
        return None
    m = _mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def cushion(side: str, rung: float, pm: float | None, ps: float | None, n: int) -> float | None:
    if pm is None or ps is None or n < MIN_HISTORY:
        return None
    room = (pm - rung + 0.5) if side == "yes" else (rung - 0.5 - pm)
    return room / max(ps, 0.30 * pm, 0.30)


class History:
    """Player-game rows (pg234 layout: sd, ta, nm, pts, m3, min, fga, st, sca, npa)."""

    def __init__(self, rows: Iterable[dict]):
        self.by_team: dict[str, dict[str, list[dict]]] = {}
        for r in rows:
            self.by_team.setdefault(r["ta"], {}).setdefault(name_token(r["nm"]), []).append(r)
        for team in self.by_team.values():
            for games in team.values():
                games.sort(key=lambda g: g["sd"])

    def lookup(self, team: str, token: str) -> list[dict]:
        for tok, games in self.by_team.get(team, {}).items():
            if re.fullmatch(tok, token):
                return games
        return []


@dataclass
class LegRow:
    schema: str
    ticker: str
    side: str
    slate_date: str
    family: str
    protected: bool
    rung: float
    ask: float | None
    matched: bool
    n_games: int
    pm20: float | None
    ps20: float | None
    min20: float | None
    fga20: float | None
    z: float | None
    gate: str            # PASS | THIN_CUSHION | NO_HISTORY | NOT_FLOOR_SIDE
    note: str | None
    result: int | None = None      # post-mortem only
    mechanism: str | None = None   # minutes | volume | efficiency | nobox


def tag_leg(leg: dict, hist: History) -> LegRow:
    t = parse_ticker(leg["ticker"])
    side = leg.get("side", "yes")
    games = hist.lookup(t["team"], t["token"])
    before = [g for g in games if g["sd"] < t["slate_date"]]
    h20 = before[-20:]
    vals = [g["m3"] if t["family"] == "3pt" else g["pts"] for g in h20]
    pm, ps = _mean(vals), _sd(vals)
    z = cushion(side, t["rung"], pm, ps, len(before))
    if side != "yes":
        gate, note = "NOT_FLOOR_SIDE", "player NO ceilings are banned on live tickets"
    elif z is None:
        gate, note = "NO_HISTORY", None
    elif t["family"] == "pts" and z < Z_FLOOR_GATE:
        gate, note = "THIN_CUSHION", "switch to a different player with cushion >= 1.5; never a tighter rung"
    else:
        gate, note = "PASS", None
    row = LegRow(SCHEMA, leg["ticker"], side, t["slate_date"], t["family"], t["protected"], t["rung"],
                 leg.get("ask"), bool(games), len(before), pm, ps,
                 _mean([g["min"] for g in h20]), _mean([g["fga"] for g in h20]), z, gate, note)
    return row


def attribute_miss(row: LegRow, box: dict | None) -> str:
    """Post-mortem label for a missed YES floor (box = realised player-game)."""
    if box is None or row.min20 is None or row.fga20 is None:
        return "nobox"
    if box["min"] < MINUTES_LOST * row.min20:
        return "minutes"
    if box["fga"] < VOLUME_LOST * row.fga20:
        return "volume"
    return "efficiency"


def ticket_counterfactual(legs: list[dict], vetoed: set[tuple[str, str]], q: float = 0.91) -> dict:
    """Two-sided counterfactual for one settled ticket.

    legs: [{ticker, side, ask, y}], vetoed: {(ticker, side)} flagged by the gate.
    Returns realised win, drop-the-leg win and expected win with replacement.
    """
    kept = [l for l in legs if (l["ticker"], l["side"]) not in vetoed]
    nv = len(legs) - len(kept)
    won = all(l["y"] == 1 for l in legs)
    kept_all = all(l["y"] == 1 for l in kept)
    return {"won": int(won), "kept_all": int(kept_all), "n_vetoed": nv,
            "exp_win_replace": (1.0 if kept_all else 0.0) * (q ** nv) if nv else float(won)}


def main(argv: list[str]) -> int:
    """Usage: cla423_postmortem.py PG234_JSONL POOL_JSON > shadow.jsonl"""
    pg_path, pool_path = argv[1], argv[2]
    with open(pg_path) as fh:
        hist = History(json.loads(line) for line in fh if line.strip())
    with open(pool_path) as fh:
        pool = json.load(fh)
    legs = pool["legs"] if isinstance(pool, dict) else pool
    for leg in legs:
        if isinstance(leg, str):
            leg = {"ticker": leg, "side": "yes"}
        if not re.match(r"^KXNBA(PTS|3PT)", leg.get("ticker", "")):
            continue
        print(json.dumps(asdict(tag_leg(leg, hist))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
