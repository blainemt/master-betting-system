#!/usr/bin/env python3
"""CLA-430 shadow post-mortem: arena official-scorer SOG bias attribution for NHL ticket legs.

RESEARCH / SHADOW ONLY. NOT EXECUTED in the authoring session (python3 refused in the
parallel runner); the jq passes in README.md are the reference implementation and the
numbers in the report come from them.

Reads (read-only, plain files only, never SQLite):
  --ledger   research/loss_autopsy/legs_all.jsonl  (or any file with the same per-leg fields)
  --rinks    research/claude_architect/reports/CLA-151_scripts/wf_feat.jsonl (as-of rink effects)
Writes:
  --out      JSONL rows, schema cla430.rinkpm.v1 (one per NHL leg) + one summary row.

It never places orders, never reads credentials and never touches production files.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict

SCHEMA = "cla430.rinkpm.v1"
BUCKET_CUT = 0.008          # |e82| above this -> high / low (same cut as CLA-151 / CLA-241)
CEILING_MARKETS = {"KXNHLPTS", "KXNHLGOAL", "KXNHLAST"}
# Elasticity of the leg's stat to the rink SOG effect.
#   0.0 = pure recording bias (scorer counts shots, goals/points unaffected)
#   1.0 = rink effect is real shot volume and points scale with it (upper bound)
ELASTICITY = {"recording": 0.0, "volume_upper": 1.0}
MATERIAL_SHARE = 0.25       # rink term must explain >= 25% of a miss margin to be "material"
GAME_STACK_WARN = 3         # >= this many NO ceilings from one game on one ticket


def bucket(e: float | None) -> str | None:
    if e is None:
        return None
    if e > BUCKET_CUT:
        return "high"
    if e < -BUCKET_CUT:
        return "low"
    return "mid"


def is_pregame(leg: dict) -> bool:
    if leg.get("placed_in_game"):
        return False
    lead = leg.get("lead_h")
    return lead is None or lead > 0


def load_rinks(path: str) -> dict[str, dict]:
    out = {}
    with open(path) as fh:
        for line in fh:
            r = json.loads(line)
            out[str(r["g"])] = r
    return out


def leg_row(leg: dict, rink: dict | None, ticket_game_ceilings: int) -> dict:
    e_h = rink.get("e82H") if rink else None
    e_a = rink.get("e82A") if rink else None
    is_ceiling = leg.get("side") == "no" and leg.get("market") in CEILING_MARKETS
    res = leg.get("result")
    thr = leg.get("thr")
    actual = leg.get("actual")
    # miss margin in stat units for a NO ceiling: how far the player went past the line
    miss_margin = None
    if is_ceiling and res == "miss" and thr is not None and actual is not None:
        miss_margin = float(actual) - float(thr) + 1.0
    shifts = {}
    shares = {}
    for name, el in ELASTICITY.items():
        mean_stat = leg.get("l10_mean")
        if e_h is None or mean_stat is None:
            shifts[name] = None
            shares[name] = None
            continue
        s = float(mean_stat) * float(e_h) * el
        shifts[name] = s
        shares[name] = (abs(s) / miss_margin) if miss_margin else None
    verdict = None
    if res == "miss" and is_ceiling:
        up = shares.get("volume_upper")
        verdict = "RINK_MATERIAL" if (up is not None and up >= MATERIAL_SHARE) else "RINK_NOT_MATERIAL"
    return {
        "schema": SCHEMA,
        "slate_date": leg.get("slate_date"),
        "combo": leg.get("combo"),
        "ticker": leg.get("ticker"),
        "market": leg.get("market"),
        "side": leg.get("side"),
        "player": leg.get("player"),
        "player_team": leg.get("player_team"),
        "game_id": str(leg.get("event_id")),
        "home": rink.get("H") if rink else None,
        "away": rink.get("A") if rink else None,
        "is_home": (leg.get("player_team") == rink.get("H")) if (rink and leg.get("player_team")) else None,
        "pregame": is_pregame(leg),
        "ask": leg.get("ask"),
        "p_leg": leg.get("cal_p") if leg.get("cal_p") is not None else leg.get("ask"),
        "result": res,
        "rink_e82_host": e_h,
        "rink_e82_visitor_own": e_a,
        "rink_matchup": (0.5 * (e_h - e_a)) if (e_h is not None and e_a is not None) else None,
        "rink_bucket": bucket(e_h),
        "is_ceiling_no": is_ceiling,
        "miss_margin": miss_margin,
        "rink_shift_stat": shifts,
        "rink_share_of_miss": shares,
        "rink_verdict": verdict,
        "ticket_game_ceilings": ticket_game_ceilings,
        "flag_game_stack": is_ceiling and ticket_game_ceilings >= GAME_STACK_WARN,
        "applied": False,
    }


def clustered_gap(rows: list[dict]) -> dict:
    """Hit minus ask, standard error clustered by game."""
    by_g: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        y = 1.0 if r["result"] == "hit" else 0.0
        by_g[r["game_id"]].append(y - float(r["ask"]))
    n = sum(len(v) for v in by_g.values())
    if n == 0:
        return {"n": 0}
    gap = sum(sum(v) for v in by_g.values()) / n
    var = sum((sum(v) - gap * len(v)) ** 2 for v in by_g.values())
    return {"n": n, "games": len(by_g), "gap": gap, "se_cl": math.sqrt(var) / n}


def run(ledger: str, rinks_path: str, out: str) -> dict:
    rinks = load_rinks(rinks_path)
    legs = []
    with open(ledger) as fh:
        for line in fh:
            leg = json.loads(line)
            if leg.get("sport") == "nhl":
                legs.append(leg)
    stack = defaultdict(int)
    for leg in legs:
        if leg.get("side") == "no" and leg.get("market") in CEILING_MARKETS and is_pregame(leg):
            stack[(leg.get("combo"), str(leg.get("event_id")))] += 1
    rows = [
        leg_row(leg, rinks.get(str(leg.get("event_id"))), stack.get((leg.get("combo"), str(leg.get("event_id"))), 0))
        for leg in legs
    ]
    test = [r for r in rows if r["pregame"] and r["is_ceiling_no"] and r["result"] in ("hit", "miss") and r["ask"] is not None]
    summary = {"schema": SCHEMA + ".summary", "n_rows": len(rows), "n_ceiling_pregame": len(test)}
    for b in ("high", "mid", "low"):
        summary["gap_" + b] = clustered_gap([r for r in test if r["rink_bucket"] == b])
    misses = [r for r in test if r["result"] == "miss"]
    summary["miss_verdicts"] = {
        v: sum(1 for r in misses if r["rink_verdict"] == v) for v in ("RINK_MATERIAL", "RINK_NOT_MATERIAL")
    }
    summary["misses_in_game_stacks"] = sum(1 for r in misses if r["flag_game_stack"])
    with open(out, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
        fh.write(json.dumps(summary) + "\n")
    return summary


def selftest() -> None:
    rink = {"g": 1, "H": "NSH", "A": "CHI", "e82H": -0.022, "e82A": 0.004}
    leg = {"sport": "nhl", "combo": "C1", "event_id": 1, "market": "KXNHLPTS", "side": "no",
           "thr": 2.0, "actual": 3, "result": "miss", "ask": 0.82, "player_team": "NSH",
           "l10_mean": 0.9, "placed_in_game": False, "lead_h": 4.0}
    r = leg_row(leg, rink, 4)
    assert r["rink_bucket"] == "low"
    assert abs(r["rink_matchup"] - (-0.013)) < 1e-12
    assert r["miss_margin"] == 2.0
    assert r["rink_shift_stat"]["recording"] == 0.0
    assert abs(r["rink_shift_stat"]["volume_upper"] - (0.9 * -0.022)) < 1e-12
    assert abs(r["rink_share_of_miss"]["volume_upper"] - 0.0099) < 1e-12
    assert r["rink_verdict"] == "RINK_NOT_MATERIAL"
    assert r["flag_game_stack"] is True
    g = clustered_gap([
        {"game_id": "a", "result": "hit", "ask": 0.9},
        {"game_id": "a", "result": "miss", "ask": 0.9},
        {"game_id": "b", "result": "hit", "ask": 0.8},
    ])
    # residuals: game a = 0.1 - 0.9 = -0.8 (n 2), game b = 0.2 (n 1); gap = -0.6/3 = -0.2
    assert abs(g["gap"] - (-0.2)) < 1e-12
    # se = sqrt((-0.8 + 0.4)^2 + (0.2 + 0.2)^2) / 3 = sqrt(0.32)/3
    assert abs(g["se_cl"] - math.sqrt(0.32) / 3) < 1e-12
    print("selftest ok")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger")
    ap.add_argument("--rinks")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        selftest()
        return 0
    if not (a.ledger and a.rinks and a.out):
        ap.error("--ledger, --rinks and --out are required unless --selftest")
    print(json.dumps(run(a.ledger, a.rinks, a.out)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
