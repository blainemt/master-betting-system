#!/usr/bin/env python3
"""CLA-926 shadow tag for bench depth (arm S926-1).

NOT EXECUTED in the research runner (python3 was refused there). Run
`python3 cla926_bench_shadow.py --selftest` before any use.

Log-only. This module never changes a booked probability, a ticket or a price.
It reads no database and makes no network call. Inputs are plain dicts.

Frozen constants come from the last walk-forward fold of CLA-926 (trained on
Dec 3-23, 2026). Do not refit before the pre-registered forward test is read.
"""
from __future__ import annotations

import json
import math
import sys
from typing import Iterable, Optional

VER = "s926-1"
CENTRE, SCALE = 0.35, 0.04
ARM_S = (-0.02517, -0.13084)   # slope applies to 30+ minute players only
ARM_B = (0.00883, -0.11709)    # slope applies to all players
ARM_F = (0.03083, -0.40250)    # slope on the flag indicator
DEEP_CUT, THIN_CUT, STAR_MIN = 0.38, 0.32, 30.0
MIN_MID, MAX_WIDTH, MIN_COMP_GAMES = 0.90, 0.05, 3


def _logit(p: float) -> float:
    p = min(0.99, max(0.01, p))
    return math.log(p / (1.0 - p))


def _sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def bench_share(games: Iterable[dict]) -> Optional[float]:
    """Competitive-game bench share of minutes.

    `games`: all of the team's games this season on earlier slates with a
    final margin of 12 or fewer, five listed starters and 195+ team minutes
    (the CLA-250 stage A/B definition), each
    {"bench_min": float, "team_min": float}.
    """
    games = list(games)
    if len(games) < MIN_COMP_GAMES:
        return None
    total = sum(g["team_min"] for g in games)
    if total <= 0:
        return None
    return sum(g["bench_min"] for g in games) / total


def shadow_row(leg: dict, bshc: Optional[float], mm10: Optional[float],
               n_comp: int = 0) -> Optional[dict]:
    """Return a shadow row for a qualifying leg, or None.

    `leg`: {"leg", "sport", "side", "stat", "k", "mid", "ask", "width",
            "team", "player_id", "slate", "ts_utc", "placed"}.
    """
    if leg.get("sport") != "NBA" or leg.get("side") != "yes":
        return None
    if leg.get("stat") not in ("pts", "reb"):
        return None
    if bshc is None or mm10 is None:
        return None
    if leg["mid"] < MIN_MID or leg["width"] > MAX_WIDTH:
        return None
    xb = (bshc - CENTRE) / SCALE
    star = mm10 >= STAR_MIN
    xs = xb if star else 0.0
    xf = 1.0 if (star and bshc >= DEEP_CUT) else 0.0
    o = _logit(leg["mid"])
    return {
        "ts_utc": leg.get("ts_utc"), "slate": leg.get("slate"),
        "leg": leg["leg"], "team": leg.get("team"),
        "player_id": leg.get("player_id"), "stat": leg["stat"], "k": leg.get("k"),
        "mid": leg["mid"], "ask": leg.get("ask"), "width": leg["width"],
        "bshc": round(bshc, 4), "n_comp": n_comp, "mm10": mm10,
        "x": round(xs, 4),
        "p_s926": round(_sigmoid(o + ARM_S[0] + ARM_S[1] * xs), 4),
        "p_b": round(_sigmoid(o + ARM_B[0] + ARM_B[1] * xb), 4),
        "p_f": round(_sigmoid(o + ARM_F[0] + ARM_F[1] * xf), 4),
        "tag": "FLAG_A" if xf == 1.0 and leg.get("ask", 0) >= 0.90 else None,
        "placed": bool(leg.get("placed", False)), "y": None, "ver": VER,
    }


def _selftest() -> int:
    games = [{"bench_min": 96.0, "team_min": 240.0}] * 6
    assert abs(bench_share(games) - 0.40) < 1e-9
    assert bench_share(games[:2]) is None
    leg = {"leg": "KXNBAPTSPROT-TEST:yes", "sport": "NBA", "side": "yes",
           "stat": "pts", "k": 15, "mid": 0.92, "ask": 0.93, "width": 0.02}
    row = shadow_row(leg, 0.40, 34.0, 6)
    assert row is not None and row["tag"] == "FLAG_A"
    # x = 1.25; logit(0.92) = 2.4423; 2.4423 - 0.02517 - 0.16355 = 2.2536 -> 0.9050
    assert abs(row["p_s926"] - 0.9050) < 0.0006, row["p_s926"]
    assert row["p_s926"] < leg["mid"]
    bench_player = shadow_row(leg, 0.40, 22.0, 6)
    assert bench_player["tag"] is None and bench_player["x"] == 0.0
    assert shadow_row({**leg, "mid": 0.85}, 0.40, 34.0) is None
    assert shadow_row({**leg, "stat": "ast"}, 0.40, 34.0) is None
    assert shadow_row({**leg, "side": "no"}, 0.40, 34.0) is None
    assert shadow_row({**leg, "sport": "NCAAB"}, 0.40, 34.0) is None
    print(json.dumps(row))
    print("selftest ok")
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    print("log-only module; import shadow_row() or run --selftest")
