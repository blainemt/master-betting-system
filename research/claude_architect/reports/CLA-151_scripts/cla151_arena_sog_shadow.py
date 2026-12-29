#!/usr/bin/env python3
"""CLA-151 prototype: as-of arena shots-on-goal factor and shadow rows.

STATUS: NOT EXECUTED. The research runner refuses python3, so this file has
never been run, including its --selftest. Every number in the CLA-151 report
came from the inline jq programs listed in README.md. Treat this as a spec in
code form and run `python3 cla151_arena_sog_shadow.py --selftest` before use.

Research only. Reads JSONL files; opens no database; places nothing.

Inputs
  games JSONL, one row per finished game, sorted or unsorted:
    {"g": 2026020301, "s": 2026, "d": "2026-11-12", "H": "OTT", "A": "COL",
     "sh": 26, "sa": 29, "neu": false}
  sh / sa = home / away shots on goal (goalie-charged). neu = neutral site.

Feature (see report section 9)
  T_g      = sh + sa
  raw_X(d) = ln( mean T over X home games before d / mean T over X road games before d )
  n_X(d)   = 2*nH*nR/(nH+nR)
  e_X(d)   = raw_X * n_X/(n_X + K)       (0 if nH < 5 or nR < 5)
  V        = 0.5*(e_H - e_A)             model that already has an opponent term
  V_own    = 0.5*e_H (home skater), e_H - 0.5*e_A (road skater)
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from typing import Dict, Iterable, List, Optional

K_DEFAULT = 200.0        # games; from cross-season covariance (report section 4)
MIN_GAMES = 5
BUCKET_CUT = 0.008       # |V| at or above this is "high"/"low"
SHADOW_VERSION = "cla151-v1"


class ArenaState:
    """Running home/road totals of both-team shots on goal per team."""

    def __init__(self) -> None:
        self.hn: Dict[str, int] = defaultdict(int)
        self.ht: Dict[str, float] = defaultdict(float)
        self.rn: Dict[str, int] = defaultdict(int)
        self.rt: Dict[str, float] = defaultdict(float)

    def update(self, game: dict) -> None:
        if game.get("neu"):
            return
        tot = float(game["sh"]) + float(game["sa"])
        self.hn[game["H"]] += 1
        self.ht[game["H"]] += tot
        self.rn[game["A"]] += 1
        self.rt[game["A"]] += tot

    def factor(self, team: str, k: float = K_DEFAULT) -> float:
        hn, rn = self.hn[team], self.rn[team]
        if hn < MIN_GAMES or rn < MIN_GAMES:
            return 0.0
        raw = math.log((self.ht[team] / hn) / (self.rt[team] / rn))
        n = 2.0 * hn * rn / (hn + rn)
        return raw * n / (n + k)


def walk_forward(games: Iterable[dict], k: float = K_DEFAULT) -> List[dict]:
    """Return one feature row per game using only games on earlier dates."""
    rows: List[dict] = []
    state = ArenaState()
    ordered = sorted(games, key=lambda x: (x["d"], x["g"]))
    i = 0
    while i < len(ordered):
        j = i
        while j < len(ordered) and ordered[j]["d"] == ordered[i]["d"]:
            j += 1
        day = ordered[i:j]
        for gm in day:                       # score the whole date first
            e_h = state.factor(gm["H"], k)
            e_a = state.factor(gm["A"], k)
            rows.append({"g": gm["g"], "d": gm["d"], "H": gm["H"], "A": gm["A"],
                         "e_home": e_h, "e_away": e_a,
                         "v_matchup": 0.5 * (e_h - e_a),
                         "v_own_home": 0.5 * e_h,
                         "v_own_road": e_h - 0.5 * e_a,
                         "n_home_games": state.hn[gm["H"]]})
        for gm in day:                       # then let the date update state
            state.update(gm)
        i = j
    return rows


def bucket(v: float) -> str:
    if v <= -BUCKET_CUT:
        return "low"
    if v >= BUCKET_CUT:
        return "high"
    return "mid"


def tilt_pmf(pmf: List[float], v: float) -> List[float]:
    """Exponential tilt: p'(x) proportional to p(x) * exp(v*x)."""
    w = [p * math.exp(v * x) for x, p in enumerate(pmf)]
    z = sum(w)
    return [x / z for x in w]


def tail(pmf: List[float], k: int) -> float:
    """P(X >= k)."""
    return 1.0 - sum(pmf[:k])


def shadow_row(feature: dict, athlete_id: str, is_home: bool, pmf: List[float],
               rung: int, side: str, asof_utc: str) -> dict:
    """Build one shadow row. Never changes the production probability."""
    v_own = feature["v_own_home"] if is_home else feature["v_own_road"]
    v = feature["v_matchup"]
    p_yes = tail(pmf, rung)
    p_yes_t = tail(tilt_pmf(pmf, v), rung)
    p_prod = p_yes if side == "yes" else 1.0 - p_yes
    p_shadow = p_yes_t if side == "yes" else 1.0 - p_yes_t
    return {
        "schema": SHADOW_VERSION, "asof_utc": asof_utc, "sport": "NHL",
        "game_id": feature["g"], "home": feature["H"], "away": feature["A"],
        "athlete_id": athlete_id, "is_home": is_home, "stat": "shots_on_goal",
        "rung": rung, "side": side,
        "arena_e_home": round(feature["e_home"], 5),
        "arena_e_away": round(feature["e_away"], 5),
        "arena_v_matchup": round(v, 5), "arena_v_own": round(v_own, 5),
        "arena_bucket": bucket(v_own), "n_home_games": feature["n_home_games"],
        "p_prod": round(p_prod, 5), "p_shadow_tilt": round(p_shadow, 5),
        "applied": False,            # shadow only: production value is untouched
        "result": None,              # filled by the grader after the game
    }


def _selftest() -> int:
    # 1. A rink that inflates both teams by 10% must be recovered with the right sign.
    games = []
    gid = 0
    teams = ["AAA", "BBB", "CCC", "DDD"]
    for rnd in range(40):
        for h in teams:
            for a in teams:
                if h == a:
                    continue
                gid += 1
                boost = 1.10 if h == "AAA" else 1.0
                games.append({"g": gid, "s": 2026, "d": "2026-%02d-%02d" % (1 + rnd // 28, 1 + rnd % 28),
                              "H": h, "A": a, "sh": 28 * boost, "sa": 27 * boost, "neu": False})
    # one team plays at most once per date in real data; the synthetic set does not,
    # which is fine for the sign and shrinkage checks below.
    rows = walk_forward(games, k=K_DEFAULT)
    last = [r for r in rows if r["H"] == "AAA"][-1]
    assert last["e_home"] > 0.0, last
    assert last["e_home"] < math.log(1.10), "shrinkage must pull below the raw effect"
    other = [r for r in rows if r["H"] == "BBB"][-1]
    assert abs(other["e_home"]) < last["e_home"]
    # 2. First date carries no information.
    assert rows[0]["e_home"] == 0.0 and rows[0]["e_away"] == 0.0
    # 3. Tilt keeps a pmf normalised and moves the tail the right way.
    pmf = [0.30, 0.36, 0.22, 0.09, 0.03]
    up = tilt_pmf(pmf, 0.02)
    assert abs(sum(up) - 1.0) < 1e-12
    assert tail(up, 3) > tail(pmf, 3)
    assert tail(tilt_pmf(pmf, -0.02), 3) < tail(pmf, 3)
    # 4. Shadow row never applies itself.
    row = shadow_row(last, "8470613", True, pmf, 3, "no", "2026-12-26T18:00:00Z")
    assert row["applied"] is False and row["arena_bucket"] in ("low", "mid", "high")
    print("selftest ok")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--games", help="games JSONL (see module docstring)")
    ap.add_argument("--k", type=float, default=K_DEFAULT)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    if not args.games:
        ap.error("--games is required unless --selftest is given")
    with open(args.games, "r", encoding="utf-8") as fh:
        games = [json.loads(line) for line in fh if line.strip()]
    for row in walk_forward(games, k=args.k):
        sys.stdout.write(json.dumps(row) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
