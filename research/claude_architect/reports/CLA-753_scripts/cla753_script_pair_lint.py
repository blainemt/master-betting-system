#!/usr/bin/env python3
"""CLA-753 script-pair lint (V2x) -- research prototype, NOT EXECUTED in the worker
runner (python3 was gated). Read-only: no orders, RFQs, network or databases.

Generalises CLA-717 V2 (never total YES + total NO on one game) to every same-game
pair that contains at least one game-line leg, in all six core sports.

Each leg gets a *miss script* (m, t):
  m = +1 if the leg tends to MISS when the leg's own team beats its spread,
      -1 if it tends to miss when the own team falls short, 0 if unmeasured/neutral;
  t = +1 if it tends to miss when the game total goes high, -1 low, 0 neutral.
For a same-game pair (a, b), convert b's m into a's team frame (flip if the teams
differ) and score s = m_a*m_b + t_a*t_b.
  s < 0  -> HAZARD  (opposite scripts: both-hit probability is BELOW the product)
  s > 0  -> STACK   (same script: both-hit ABOVE the product; makers charge for it)
  s == 0 -> NEUTRAL
Only components measured at |z| >= 3 in CLA-753 (or CLA-717 for V2) are non-zero.

Usage:
  python3 cla753_script_pair_lint.py --pool data/prewarm_pool/latest_pool.json \
      --ticket legs.json --shadow-out shadow_cla753_pairs.jsonl
  python3 cla753_script_pair_lint.py --self-check
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable

VERSION = "cla753_v2x_0.1"
STACK_CAP_PER_GAME = 2  # same-script pairs allowed per game per ticket (concentration cap)

# (sport, leg_class) -> (m, t). leg_class values are produced by classify().
# Evidence column in the report, section 4.1.
SIGNATURES: dict[tuple[str, str], tuple[int, int]] = {
    # player NO ceilings
    ("NBA", "prop_no"): (+1, +1),        # Q7: -3.5 pp own beats spread by 12+, -2.1 pp total +15
    ("NFL", "rush_no"): (+1, 0),         # Q1d: hit 0.816 own14 vs 0.920; total +14 weaker (1.42x)
    ("NFL", "rec_no"): (0, +1),          # Q1d: hit 0.849-0.861 total +14 vs 0.908-0.915
    ("NHL", "pts_no"): (+1, +1),         # Q2b: hit 0.869 if own win vs 0.957; 0.865 at 7+ goals
    ("NHL", "sog_no"): (0, 0),           # Q2b: rho -0.007 win, +0.010 total: script-neutral
    ("MLB", "k_no"): (0, -1),            # Q5: ceiling NO hit 0.921 in <=5-run games vs 0.972 in 12+
    # player YES floors (always *PROT on Kalshi)
    ("NBA", "prop_yes"): (-1, 0),        # Q7: -2.9 pp when opp beats spread by 12+ (SE 2.2, weak)
    ("NFL", "rush_yes"): (-1, 0),        # Q1d: hit 0.814 opp14 vs 0.918
    ("NFL", "rec_yes"): (-1, -1),        # Q1d: hit 0.849-0.862 opp14; 0.850-0.853 total -14
    ("NHL", "sog_yes"): (0, 0),          # Q2b: neutral
    ("MLB", "k_yes"): (0, +1),           # Q5: floor hit 0.859 in 12+ run games vs 0.938 in <=5
    # game lines (any sport); the team is the leg's team
    ("*", "spread_no"): (+1, 0),         # NO on "team wins by k+": misses when team over-performs
    ("*", "spread_yes"): (-1, 0),
    ("*", "ml_yes"): (-1, 0),
    ("*", "team_total_no"): (+1, +1),
    ("*", "team_total_yes"): (-1, -1),
    ("*", "total_no"): (0, +1),          # NO Over (tail-total booster): misses when total high
    ("*", "total_yes"): (0, -1),         # YES Over a low line: misses when total low
}
GAME_LINE_CLASSES = {"spread_no", "spread_yes", "ml_yes", "team_total_no", "team_total_yes",
                     "total_no", "total_yes"}


@dataclass
class Leg:
    ticker: str
    side: str
    sport: str
    game: str
    team: str | None
    leg_class: str
    player: str | None = None
    p_use: float | None = None
    flags: list[str] = field(default_factory=list)


def classify(raw: dict) -> Leg:
    """Map a pool leg to (sport, leg_class). Pool fields per prewarm_pool: ticker, side,
    sport, kind, game_key, player, team. Unknown kinds fall back to 'other' (neutral)."""
    sport = str(raw.get("sport") or raw.get("sp") or "").upper()
    side = str(raw.get("side") or raw.get("s") or "yes").lower()
    kind = str(raw.get("kind") or "").lower()
    series = str(raw.get("series") or raw.get("ser") or raw.get("ticker", "").split("-")[0]).upper()
    if kind in ("spread", "team_total", "total", "tail_total", "moneyline", "ml"):
        base = {"tail_total": "total", "moneyline": "ml", "ml": "ml"}.get(kind, kind)
        cls = f"{base}_{side}"
        if base == "ml" and side == "no":
            cls = "spread_no"  # NO on "team wins" behaves like NO on a 0.5 spread
    else:
        stat = "other"
        if sport == "NFL":
            stat = "rush" if "RUSH" in series else ("rec" if ("REC" in series) else "other")
        elif sport == "NHL":
            stat = "sog" if ("SOG" in series or "SHOT" in series) else (
                "pts" if any(x in series for x in ("PTS", "POINT", "GOAL", "AST")) else "other")
        elif sport == "MLB":
            stat = "k" if ("KS" in series or "STRIKE" in series or series.endswith("K")) else "other"
        elif sport in ("NBA", "NCAAB"):
            stat = "prop"
        cls = f"{stat}_{side}"
    return Leg(ticker=str(raw.get("ticker") or raw.get("tk")), side=side, sport=sport,
               game=str(raw.get("game_key") or raw.get("gk") or raw.get("game") or ""),
               team=raw.get("team"), leg_class=cls, player=raw.get("player"),
               p_use=raw.get("p_use") or raw.get("prob"))


def signature(leg: Leg) -> tuple[int, int]:
    return SIGNATURES.get((leg.sport, leg.leg_class)) or SIGNATURES.get(("*", leg.leg_class)) or (0, 0)


def pair_score(a: Leg, b: Leg) -> int | None:
    """Return s for a same-game pair with at least one game-line leg, else None."""
    if a.game != b.game or not a.game:
        return None
    if a.leg_class not in GAME_LINE_CLASSES and b.leg_class not in GAME_LINE_CLASSES:
        return None  # player-player pairs: handled by V3/V4/K6 caps, not by V2x
    ma, ta = signature(a)
    mb, tb = signature(b)
    if a.team and b.team and a.team != b.team:
        mb = -mb  # opponent over-performing = own team under-performing
    elif (ma and mb) and not (a.team and b.team):
        mb = 0  # team unknown: do not guess the margin frame
    return ma * mb + ta * tb


def tail_middle(a: Leg, b: Leg) -> bool:
    """CAP-L NFL/NCAAF tail middle (report section 3.3): NO on a big alt spread plus YES on
    a low game total in the same game. Favourite blowouts and very low totals co-occur at
    0.34x the independent rate in NFL 1999-2026."""
    if a.game != b.game or not a.game or a.sport not in ("NFL", "NCAAF"):
        return False
    return {a.leg_class, b.leg_class} == {"spread_no", "total_yes"}


def lint_ticket(legs: Iterable[Leg]) -> dict:
    legs = list(legs)
    hazards, stacks = [], {}
    for a, b in itertools.combinations(legs, 2):
        if tail_middle(a, b):
            hazards.append((a.ticker, b.ticker, "CAP_L_TAIL_MIDDLE"))
            continue
        s = pair_score(a, b)
        if s is None or s == 0:
            continue
        if s < 0:
            hazards.append((a.ticker, b.ticker, s))
        else:
            stacks.setdefault(a.game, []).append((a.ticker, b.ticker, s))
    over_cap = {g: len(v) for g, v in stacks.items() if len(v) > STACK_CAP_PER_GAME}
    verdict = "BLOCK_V2X_HAZARD" if hazards else ("WARN_SCRIPT_STACK" if over_cap else "PASS")
    return {"verdict": verdict, "hazard_pairs": hazards,
            "stack_pairs": sum(len(v) for v in stacks.values()), "stack_over_cap": over_cap}


def greedy_select(cands: list[Leg], chosen: list[Leg] | None = None) -> tuple[list[Leg], list[dict]]:
    """Add candidates in the given order (caller sorts by kappa / p_use); skip any leg that
    would create a hazard pair or push a game past the stack cap. Returns chosen, skips."""
    chosen = list(chosen or [])
    skips = []
    for c in cands:
        trial = lint_ticket(chosen + [c])
        if trial["verdict"] == "PASS":
            chosen.append(c)
        else:
            skips.append({"ticker": c.ticker, "reason": trial["verdict"]})
    return chosen, skips


def _load(path: str) -> list[dict]:
    with open(path) as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        data = data.get("legs", [])
    return [({"ticker": d} if isinstance(d, str) else d) for d in data]


def self_check() -> int:
    L = lambda **k: Leg(**{"side": "no", "sport": "NFL", "game": "G1", "team": "KC", **k})
    rb_no = L(ticker="RB_NO", leg_class="rush_no", player="RB1")
    own_spread_no = L(ticker="KC_SPR_NO", leg_class="spread_no")
    opp_spread_no = L(ticker="LV_SPR_NO", leg_class="spread_no", team="LV")
    tail_no = L(ticker="TOT_NO", leg_class="total_no", team=None)
    tot_yes = L(ticker="TOT_YES", leg_class="total_yes", team=None, side="yes")
    rec_no = L(ticker="WR_NO", leg_class="rec_no", player="WR1")
    checks = [
        (pair_score(rb_no, own_spread_no), 1),     # same script -> stack
        (pair_score(rb_no, opp_spread_no), -1),    # opposite -> hazard
        (pair_score(rec_no, tail_no), 1),          # receiving NO + NO Over: stack
        (pair_score(rec_no, tot_yes), -1),         # receiving NO + YES Over low line: hazard
        (pair_score(tail_no, tot_yes), -1),        # CLA-717 V2 middle is a special case
        (pair_score(rb_no, rec_no), None),         # player-player: out of scope
    ]
    nhl_sog = Leg(ticker="SOG_NO", side="no", sport="NHL", game="G2", team="BOS", leg_class="sog_no")
    nhl_opp = Leg(ticker="NYR_SPR_NO", side="no", sport="NHL", game="G2", team="NYR", leg_class="spread_no")
    checks.append((pair_score(nhl_sog, nhl_opp), 0))  # SOG is script-neutral
    ok = all(got == want for got, want in checks)
    sel, skips = greedy_select([rb_no, own_spread_no, opp_spread_no, tail_no, tot_yes])
    ok &= [x.ticker for x in sel] == ["RB_NO", "KC_SPR_NO", "TOT_NO"]
    ok &= [s["ticker"] for s in skips] == ["LV_SPR_NO", "TOT_YES"]
    print("self-check", "PASS" if ok else "FAIL", checks, [x.ticker for x in sel], skips)
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticket", help="JSON list of legs on one ticket")
    ap.add_argument("--pool", help="pool file used to enrich ticker-only legs")
    ap.add_argument("--shadow-out")
    ap.add_argument("--self-check", action="store_true")
    a = ap.parse_args(argv)
    if a.self_check:
        return self_check()
    if not a.ticket:
        ap.error("--ticket required")
    pool = {d.get("ticker") or d.get("tk"): d for d in (_load(a.pool) if a.pool else [])}
    legs = [classify({**pool.get(d.get("ticker"), {}), **d}) for d in _load(a.ticket)]
    res = lint_ticket(legs)
    row = {"gate_version": VERSION, "eval_ts": datetime.now(timezone.utc).isoformat(),
           "n_legs": len(legs), **res,
           "signatures": {l.ticker: [l.sport, l.leg_class, *signature(l)] for l in legs}}
    print(json.dumps(row))
    if a.shadow_out:
        with open(a.shadow_out, "a") as fh:
            fh.write(json.dumps(row) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
