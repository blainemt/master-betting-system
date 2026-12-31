#!/usr/bin/env python3
"""CLA-909 prototype: season-forward drive / paint twin, log-only shadow row.

STATUS: PROTOTYPE. NEVER EXECUTED (python3 is refused in the Claude Architect
runner). Every number in the CLA-909 report came from the inline jq programs in
PROGRAMS.md, not from this file. Research only: this module reads JSON files and
writes one JSONL shadow file. It never opens a database, never calls Kalshi,
never changes a probability, a gate, a stake or an order.

Inputs (read-only)
  data/nba_factors/summary_slim/*.json   2025-26 play-by-play, slim layout
  data/raw/nba_v2/summary/*.json         2026-27 ESPN summaries, full layout
Output
  research/claude_architect/reports/CLA-909_scripts/shadow_cla909.jsonl
"""
from __future__ import annotations

import glob
import json
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Iterable

HOLDOUT_UTC = "2026-12-27T08:00Z"   # games at or after this instant are sealed
SHOT_RE = re.compile(r"Shot|Layup|Dunk|Hook|Bank|Roll")
NOT_SHOT_RE = re.compile(r"Turnover|Foul|Rebound")
FOOT_RE = re.compile(r"(\d+)-foot")
WINDOW = 20            # games in the as-of window (12 for the short-history variant)
FLOOR_IDX = 2          # 3rd lowest of the last 20  -> in-sample floor rate >= 18/20
CEIL_IDX = 17          # 18th of the last 20, plus 1 -> in-sample NO rate >= 18/20
MIN_TEAM_GAMES = 8     # opponent as-of table needs this many earlier games


@dataclass
class Line:
    pts: int = 0
    reb: int = 0
    ast: int = 0
    fga: int = 0
    fta: int = 0
    trip: int = 0      # free-throw trips ("1 of N" plays)
    drv: int = 0       # field-goal attempts whose play type contains "Driving"
    pnt: int = 0       # two-point attempts from 8 ft or closer (paint twin)
    rim: int = 0       # two-point attempts from 4 ft or closer


@dataclass
class Game:
    gid: str
    date: str
    teams: dict = field(default_factory=dict)      # team id -> final score
    players: dict = field(default_factory=dict)    # athlete id -> (team id, Line)


def _norm(raw: dict) -> tuple[str, str, dict, list] | None:
    """Return (game id, ISO date, {team: score}, plays) for either layout."""
    if "header" in raw:
        comp = raw["header"]["competitions"][0]
        if comp["date"] >= HOLDOUT_UTC:            # check the date before any result
            return None
        teams = {c["id"]: int(c["score"]) for c in comp["competitors"]}
        plays = [
            {
                "t": (p.get("type") or {}).get("text", ""),
                "x": p.get("text", ""),
                "h": p.get("homeScore", 0),
                "a": p.get("awayScore", 0),
                "tm": (p.get("team") or {}).get("id"),
                "ath": [q["athlete"]["id"] for q in p.get("participants", []) if "athlete" in q],
            }
            for p in raw.get("plays", [])
        ]
        return comp["id"], comp["date"], teams, plays
    teams = {c["id"]: int(c["score"]) for c in raw["competitors"]}
    plays = [
        {"t": p.get("t", ""), "x": p.get("x", ""), "h": p["h"], "a": p["a"],
         "tm": p.get("tm"), "ath": p.get("ath", [])}
        for p in raw.get("plays", [])
    ]
    return raw["id"], raw["date"], teams, plays


def parse_game(raw: dict) -> Game | None:
    n = _norm(raw)
    if n is None:
        return None
    gid, date, teams, plays = n
    g = Game(gid, date, teams)
    prev = 0
    for p in plays:
        tot = p["h"] + p["a"]
        delta, prev = tot - prev, tot              # points come from the score change
        if not p["ath"] or p["tm"] is None:
            continue
        who = p["ath"][0]
        line = g.players.setdefault(who, (p["tm"], Line()))[1]
        t, x = p["t"], p["x"]
        if "Free Throw" in t:
            line.fta += 1
            line.pts += delta
            line.trip += 1 if "1 of" in t else 0
        elif "Rebound" in t:
            line.reb += 1
        elif SHOT_RE.search(t) and not NOT_SHOT_RE.search(t):
            made = " makes " in x
            three = "three point" in x
            m = FOOT_RE.search(x)
            dist = int(m.group(1)) if m else None
            line.fga += 1
            line.pts += delta
            line.drv += 1 if "Driving" in t else 0
            if not three:
                near = re.search(r"Layup|Dunk|Tip|Roll", t) is not None
                line.pnt += 1 if (dist <= 8 if dist is not None else (near or "Hook" in t)) else 0
                line.rim += 1 if (dist <= 4 if dist is not None else near) else 0
            if made and "assists" in x and len(p["ath"]) > 1:
                g.players.setdefault(p["ath"][1], (p["tm"], Line()))[1].ast += 1
    return g


def load_games(patterns: Iterable[str]) -> list[Game]:
    seen, out = set(), []
    for pat in patterns:
        for path in sorted(glob.glob(pat)):
            if path.endswith(".receipt.json"):
                continue
            with open(path) as fh:
                g = parse_game(json.load(fh))
            if g and g.gid not in seen and len(g.teams) == 2:
                seen.add(g.gid)
                out.append(g)
    return sorted(out, key=lambda z: z.date)


def season_of(date: str) -> str:
    return "A" if date < "2026-08" else "B"


def build_rows(games: list[Game], window: int = WINDOW) -> list[dict]:
    """One row per player-game. Every feature uses earlier games of the same season only."""
    lo, hi = (FLOOR_IDX, CEIL_IDX) if window == 20 else (1, window - 2)
    hist: dict = defaultdict(list)                 # (season, athlete) -> earlier lines
    allowed: dict = defaultdict(list)              # (season, team) -> what its defence allowed
    rows = []
    for g in games:
        s = season_of(g.date)
        tot = defaultdict(lambda: Line())
        for _, (tm, ln) in g.players.items():
            for k in ("drv", "pnt", "fga"):
                setattr(tot[tm], k, getattr(tot[tm], k) + getattr(ln, k))
        tms = list(g.teams)
        for who, (tm, ln) in g.players.items():
            opp = tms[1] if tm == tms[0] else tms[0]
            h, d = hist[(s, who)], allowed[(s, opp)]
            if len(h) >= window and len(d) >= MIN_TEAM_GAMES:
                last = h[-window:]
                sp = sorted(z["pts"] for z in last)
                sa = sorted(z["ast"] for z in last)
                fga = max(sum(z["fga"] for z in last), 1)
                rows.append({
                    "season": s, "game_id": g.gid, "date": g.date[:10], "athlete_id": who,
                    "team": tm, "opp": opp, "n_prior": len(h),
                    "pts": ln.pts, "ast": ln.ast,
                    "kf_pts": sp[lo], "kc_pts": sp[hi] + 1, "kf_ast": sa[lo], "kc_ast": sa[hi] + 1,
                    "mu_pts": sum(sp) / window, "mu_ast": sum(sa) / window,
                    "d20": sum(z["drv"] for z in last) / window,
                    "dsh": sum(z["drv"] for z in last) / max(sum(z["tdrv"] for z in last), 1),
                    "ddiet": sum(z["drv"] for z in last) / fga,
                    "pdiet": sum(z["pnt"] for z in last) / fga,
                    "trip": sum(z["trip"] for z in last) / window,
                    "od": sum(z["drv"] for z in d) / len(d),
                    "opn": sum(z["pnt"] for z in d) / len(d),
                    "opa": sum(z["pts"] for z in d) / len(d),
                    "ofa": sum(z["fga"] for z in d) / len(d),
                })
        for who, (tm, ln) in g.players.items():     # update history after the row is cut
            hist[(s, who)].append({"pts": ln.pts, "ast": ln.ast, "fga": ln.fga, "drv": ln.drv,
                                   "pnt": ln.pnt, "trip": ln.trip, "tdrv": tot[tm].drv})
        for tm in tms:
            opp = tms[1] if tm == tms[0] else tms[0]
            allowed[(s, tm)].append({"drv": tot[opp].drv, "pnt": tot[opp].pnt,
                                     "fga": tot[opp].fga, "pts": g.teams[opp]})
    return rows


def shadow_row(row: dict, season_stats: dict) -> dict:
    """Log-only record. `season_stats` holds the current season's running mean and SD
    of each feature (never the previous season's: the twin's level moved 7-9% between
    seasons, report section 4). No field here may be read by a gate or a pricer."""
    z = {k: (row[k] - season_stats[k]["mean"]) / season_stats[k]["sd"]
         for k in ("d20", "dsh", "ddiet", "pdiet", "trip", "od", "opn")}
    return {
        "schema": "cla909.drive_paint_shadow.v1",
        "game_id": row["game_id"], "athlete_id": row["athlete_id"], "date": row["date"],
        "window_games": WINDOW, "n_prior": row["n_prior"],
        "z": {k: round(v, 3) for k, v in z.items()},
        "flags": {
            "OPP_PAINT_SOFT": z["opn"] > 0.43,      # watch flag H-909-1, log only
            "HIGH_DRIVE_SHARE": z["dsh"] > 0.43,    # watch flag H-909-2, log only
        },
        "p_shift": 0.0,                              # constant: this layer never moves p
        "action": "LOG_ONLY",
    }


def logistic(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


if __name__ == "__main__":
    games = load_games([
        "data/nba_factors/summary_slim/*.json",
        "data/raw/nba_v2/summary/*.json",
    ])
    rows = build_rows(games)
    print(json.dumps({"games": len(games), "rows": len(rows)}))
