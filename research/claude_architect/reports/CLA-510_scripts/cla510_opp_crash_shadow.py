#!/usr/bin/env python3
"""CLA-510 shadow writer: opponent rebound-contest pressure (cross-sport transfer of NBA-02).

STATUS: written 2026-12-28, NEVER EXECUTED (python3 refused in the authoring runner).
Run `python3 cla510_opp_crash_shadow.py --selftest` before trusting any output.

Research / shadow only. Reads JSONL player-game rows; writes JSONL shadow rows.
It never opens a database, never touches live code, never sends orders or RFQs.
Every emitted row has action="log_only", leg_adjust_pp=0.0, max_stake_change_usd=0.0.

Input row (one per player-game, any order):
  {"g": game_id, "d": "YYYY-MM-DD" (UTC slate date), "t": team_id, "o": opp_team_id,
   "p": player_id, "min": minutes, "oreb": int, "dreb": int}
Shadow features use only rows with d strictly before the target game's d.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict

SCHEMA = "cla510.oppcrash.v1"

# Frozen cuts (do not re-tune on forward data).
CUTS = {
    "NCAAB": {"opp_orb": (0.2947, 0.3446), "opp_drb": (0.6993, 0.7416), "game_orb": (0.603, 0.681)},
    "NBA": {"opp_orb": (0.256, 0.2936)},  # CLA-139 definition (player-credited)
}
MIN_TEAM_GAMES = 5
MIN_PLAYER_GAMES = 5
MIN_PLAYER_MINUTES = 60.0


def tercile(x, cuts):
    if x is None:
        return None
    lo, hi = cuts
    return "T0" if x < lo else ("T1" if x < hi else "T2")


def poisson_ge(m: float, k: int) -> float:
    """P(X >= k) for X ~ Poisson(m)."""
    if k <= 0:
        return 1.0
    term, cdf = math.exp(-m), 0.0
    for j in range(k):
        cdf += term
        term *= m / (j + 1)
    return max(0.0, 1.0 - cdf)


class AsOf:
    def __init__(self):
        self.team = defaultdict(lambda: {"n": 0, "OR": 0, "DR": 0, "oOR": 0, "oDR": 0})
        self.player = defaultdict(lambda: {"n": 0, "min": 0.0, "or": 0, "dr": 0})

    def team_feats(self, tid):
        s = self.team[tid]
        if s["n"] < MIN_TEAM_GAMES:
            return None
        orb = s["OR"] / max(s["OR"] + s["oDR"], 1)
        drb = s["DR"] / max(s["DR"] + s["oOR"], 1)
        return {"n": s["n"], "orb": orb, "drb": drb}

    def player_feats(self, pid):
        s = self.player[pid]
        if s["n"] < MIN_PLAYER_GAMES or s["min"] < MIN_PLAYER_MINUTES:
            return None
        return {"n": s["n"], "pmin": s["min"] / s["n"], "r_or": s["or"] / s["min"], "r_dr": s["dr"] / s["min"]}

    def update_day(self, rows):
        tg = defaultdict(lambda: {"OR": 0, "DR": 0})
        for r in rows:
            k = (r["g"], r["t"])
            tg[k]["OR"] += r["oreb"]
            tg[k]["DR"] += r["dreb"]
            ps = self.player[r["p"]]
            ps["n"] += 1
            ps["min"] += r["min"]
            ps["or"] += r["oreb"]
            ps["dr"] += r["dreb"]
        opp_of = {(r["g"], r["t"]): r["o"] for r in rows}
        for (g, t), v in tg.items():
            o = opp_of[(g, t)]
            ov = tg.get((g, o))
            if ov is None:
                continue
            s = self.team[t]
            s["n"] += 1
            s["OR"] += v["OR"]
            s["DR"] += v["DR"]
            s["oOR"] += ov["OR"]
            s["oDR"] += ov["DR"]


def shadow_row(sport, r, asof: AsOf):
    pf = asof.player_feats(r["p"])
    of = asof.team_feats(r["o"])
    if pf is None or of is None:
        return None
    cuts = CUTS[sport]
    m = (pf["r_or"] + pf["r_dr"]) * pf["pmin"]
    return {
        "schema": SCHEMA, "sport": sport, "slate_date": r["d"], "game": r["g"], "team": r["t"], "opp": r["o"],
        "player": r["p"], "prior_games": pf["n"], "pmin_asof": round(pf["pmin"], 2),
        "reb_per_min_asof": round(pf["r_or"] + pf["r_dr"], 4), "exp_reb_baseline": round(m, 3),
        "opp_orb_asof": round(of["orb"], 4), "opp_drb_asof": round(of["drb"], 4), "opp_games_prior": of["n"],
        "opp_orb_tercile": tercile(of["orb"], cuts["opp_orb"]),
        "opp_drb_tercile": tercile(of["drb"], cuts["opp_drb"]) if "opp_drb" in cuts else None,
        "flag_opp_crash": of["orb"] >= cuts["opp_orb"][1],
        "flag_opp_soft": of["orb"] < cuts["opp_orb"][0],
        "action": "log_only", "promoted": False, "leg_adjust_pp": 0.0, "max_stake_change_usd": 0.0,
        "graded": {"reb": None, "oreb": None, "dreb": None, "min": None},
    }


def run(sport, rows):
    by_day = defaultdict(list)
    for r in rows:
        by_day[r["d"]].append(r)
    asof, out = AsOf(), []
    for d in sorted(by_day):
        day = by_day[d]
        for r in day:                      # emit with state through d-1 only
            s = shadow_row(sport, r, asof)
            if s:
                out.append(s)
        asof.update_day(day)               # then update with day d
    return out


def selftest():
    rows = []
    # Team A crashes (OREB 15), team B soft (OREB 5); six earlier days, then a target day.
    for i in range(6):
        d = f"2026-11-0{i + 1}"
        g = f"G{i}"
        rows += [{"g": g, "d": d, "t": "A", "o": "B", "p": "a1", "min": 30, "oreb": 15, "dreb": 20},
                 {"g": g, "d": d, "t": "B", "o": "A", "p": "b1", "min": 30, "oreb": 5, "dreb": 18}]
    rows += [{"g": "GX", "d": "2026-11-09", "t": "B", "o": "A", "p": "b1", "min": 30, "oreb": 1, "dreb": 2}]
    out = run("NCAAB", rows)
    tgt = [r for r in out if r["game"] == "GX"]
    assert len(tgt) == 1, tgt
    row = tgt[0]
    # A's as-of ORB = 90 / (90 + 108) = 0.4545 -> crash flag
    assert abs(row["opp_orb_asof"] - 90 / 198) < 1e-3, row
    assert row["flag_opp_crash"] is True and row["opp_orb_tercile"] == "T2"
    assert row["prior_games"] == 6 and row["graded"]["reb"] is None  # target game's own line not used
    assert row["action"] == "log_only" and row["max_stake_change_usd"] == 0.0
    assert abs(poisson_ge(2.0, 1) - (1 - math.exp(-2))) < 1e-12
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sport", default="NCAAB", choices=sorted(CUTS))
    ap.add_argument("--input")
    ap.add_argument("--output")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if not a.input or not a.output:
        sys.exit("need --input and --output (or --selftest)")
    with open(a.input) as f:
        rows = [json.loads(x) for x in f if x.strip()]
    with open(a.output, "w") as f:
        for r in run(a.sport, rows):
            f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
