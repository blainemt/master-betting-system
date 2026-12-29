#!/usr/bin/env python3
"""CLA-382 leg-selection rule engine (shadow prototype, standard library only).

Research only. This module never places orders, sends or accepts RFQs, loads
credentials, opens a database, or touches production code. It reads candidate
legs from a JSONL file and writes shadow rows to stdout.

NOT EXECUTED in the parallel runner (python3 was refused). It mirrors the jq
programs in README.md; the W3 kappa-ranked rows are the parity reference:
100x -> 46 legs, multiplier 104, p_win 0.00743, R 0.775 on the Dec 27 seed.

Rules are those of report section 5. Every rule marked PROPOSED needs Blaine's
yes before it touches a live ticket; STANDING rules are already in force.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Dict, Iterable, List, Optional, Tuple

CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED = {"ncaab", "cbb"}          # STANDING: no NCAAB legs on live tickets

FLOOR_DEFAULT = 0.85                       # Blaine's requested probability floor (default)
MAX_WIDTH_C = 5                            # STANDING (CLA-125/363): quote width above 5c vetoed
ASK_CEIL = 0.98                            # STANDING (CLA-363): 98c+ asks vetoed
PROT_YES_MIN_ASK = 0.96                    # STANDING (CLA-369): *PROT YES under 96c vetoed
MAX_GAME_SHARE = 0.25                      # PROPOSED (CLA-372): price, not accuracy
MAX_LINE_LEGS_PER_GAME = 2                 # PROPOSED (CLA-374: line legs rho 0.10-0.17)
MAX_NEW_CATEGORY_PER_TICKET = 1            # PROPOSED (this report, P7)
NEW_CATEGORY_N = 30                        # CLA-196 definition
MODEL_DISAGREE_C = 0.02                    # shadow flag (this report, P3)
BOOK_DISAGREE_PP = 3.0                     # shadow flag (CLA-285), as-of only
DABBLE_LEGS = 16                           # STANDING: exactly 16


def _r(x: Optional[float], nd: int) -> Optional[float]:
    """Round half away from zero, matching jq round."""
    if x is None:
        return None
    m = 10 ** nd
    v = abs(x) * m
    out = math.floor(v + 0.5) / m
    return out if x >= 0 else -out


def leg_class(leg: Dict) -> str:
    fam = str(leg.get("family") or "").upper()
    if leg.get("class5"):
        return str(leg["class5"])
    side = str(leg.get("side", "yes")).lower()
    is_line = any(k in fam for k in ("GAME", "SPREAD", "TOTAL"))
    if is_line:
        return "LINE_" + side
    if side == "no":
        return "NO_PROP"
    return "PROT_YES" if leg.get("is_prot") else "YES_PROP"


def p_leg(leg: Dict) -> Optional[float]:
    """Leg probability of record: the mid of a tight two-sided quote (CLA-184/274)."""
    bid, ask = leg.get("bid"), leg.get("ask")
    if bid is None or ask is None or bid <= 0:
        return None
    if (ask - bid) * 100 > MAX_WIDTH_C + 1e-9:
        return None
    return (bid + ask) / 2.0


def kappa(ask: float, p: float) -> Optional[float]:
    """Multiplier efficiency ln(ask)/ln(p): share of the log-probability cost that buys multiplier."""
    if not (0 < ask < 1 and 0 < p < 1):
        return None
    return math.log(ask) / math.log(p)


def admit(leg: Dict, floor: float = FLOOR_DEFAULT, venue: str = "kalshi",
          decision_ts: Optional[int] = None) -> Dict:
    """Return a shadow admission row. decision_effect is 'none' for every PROPOSED flag."""
    sport = str(leg.get("sport", "")).lower()
    cls = leg_class(leg)
    ask = leg.get("ask")
    p = p_leg(leg)
    vetoes: List[str] = []
    flags: List[str] = []
    if sport not in CORE6:
        vetoes.append("V1_NON_CORE_SPORT")
    if venue == "kalshi" and sport in LIVE_EXCLUDED:
        vetoes.append("V2_NCAAB_LIVE_EXCLUDED")
    if p is None:
        vetoes.append("V3_WIDE_OR_ONE_SIDED")
    elif p < floor:
        vetoes.append("V4_BELOW_FLOOR")
    if venue == "kalshi" and ask is not None and ask >= ASK_CEIL:
        vetoes.append("V5_ASK_98C_PLUS")
    if venue == "kalshi" and cls == "YES_PROP":
        vetoes.append("V6_NEEDS_PROT_TWIN")
    if venue == "kalshi" and cls == "PROT_YES" and ask is not None and ask < PROT_YES_MIN_ASK:
        vetoes.append("V7_PROT_YES_SUB96")
    # Shadow-only flags (never change the decision)
    if (leg.get("cell_prior_n") is not None and leg["cell_prior_n"] < NEW_CATEGORY_N
            and cls != "PROT_YES"):
        flags.append("NEW_CATEGORY")
    cal = leg.get("cal_p")
    if cal is not None and ask is not None and cal - ask <= -MODEL_DISAGREE_C:
        flags.append("MODEL_DISAGREE")
    if cal is not None and ask is not None and cal - ask >= MODEL_DISAGREE_C:
        flags.append("MODEL_EDGE_IGNORED")
    bp, bts = leg.get("book_p"), leg.get("book_ts")
    book_asof = bp is not None and bts is not None and decision_ts is not None and bts <= decision_ts
    if book_asof and ask is not None and 100 * (bp - ask) <= -BOOK_DISAGREE_PP:
        flags.append("BOOK_DISAGREE_ASOF")
    return {
        "schema": "cla382.leg_rule.v1",
        "shadow_only": True,
        "leg_id": "%s:%s" % (leg.get("ticker"), leg.get("side", "yes")),
        "sport": sport, "class5": cls, "player": leg.get("player"),
        "game_id": leg.get("game_id"), "family": leg.get("family"),
        "ask": ask, "p_leg": p, "kappa": kappa(ask, p) if p and ask else None,
        "admit": not vetoes, "vetoes": vetoes, "flags": flags,
        "book_asof": book_asof, "decision_effect": "veto" if vetoes else "none",
    }


def safest_per_player(rows: Iterable[Tuple[Dict, Dict]]) -> List[Tuple[Dict, Dict]]:
    """One leg per player: the highest-p_leg admitted rung; ties by narrower width.

    STANDING: if that rung is at its exposure cap, the player is skipped, never
    replaced by a tighter rung on the same player (see build_ticket)."""
    best: Dict[str, Tuple[Dict, Dict]] = {}
    for leg, row in rows:
        if not row["admit"]:
            continue
        key = str(leg.get("player") or row["leg_id"])
        cur = best.get(key)
        cand = (-(row["p_leg"] or 0), leg.get("width_c", 99))
        if cur is None or cand < (-(cur[1]["p_leg"] or 0), cur[0].get("width_c", 99)):
            best[key] = (leg, row)
    return list(best.values())


def build_ticket(pool: List[Tuple[Dict, Dict]], target_mult: float,
                 capped_ids: Optional[set] = None, rank: str = "kappa") -> Dict:
    """Fill a Kalshi ladder rung. rank='kappa' (PROPOSED default) or 'mid' (comparison)."""
    capped_ids = capped_ids or set()
    cands = [(l, r) for (l, r) in safest_per_player(pool) if r["leg_id"] not in capped_ids]
    if rank == "kappa":
        cands.sort(key=lambda t: (-(t[1]["kappa"] or 0), -(t[1]["p_leg"] or 0)))
    else:
        cands.sort(key=lambda t: (-(t[1]["p_leg"] or 0), t[0].get("width_c", 99)))
    chosen: List[Tuple[Dict, Dict]] = []
    la = lm = 0.0
    for leg, row in cands:
        chosen.append((leg, row))
        la += math.log(row["ask"])
        lm += math.log(row["p_leg"])
        if -la >= math.log(target_mult):
            break
    else:
        return {"target": target_mult, "reached": False, "legs": len(chosen),
                "max_mult": _r(math.exp(-la), 1) if chosen else None}
    k = len(chosen)
    games: Dict[str, int] = {}
    new_cat = 0
    for leg, row in chosen:
        games[str(row["game_id"])] = games.get(str(row["game_id"]), 0) + 1
        new_cat += "NEW_CATEGORY" in row["flags"]
    share = max(games.values()) / k
    return {
        "schema": "cla382.ticket_rule.v1", "shadow_only": True, "target": target_mult,
        "reached": True, "legs": k, "mult": round(math.exp(-la)),
        "p_win": _r(math.exp(lm), 5), "R": _r(math.exp(lm - la), 3),
        "exp_miss": _r(sum(1 - r["p_leg"] for _, r in chosen), 2),
        "games": len(games), "max_game_share_pct": round(100 * share),
        "audit": {
            "protected_picks": "REQUIRED_ON",
            "game_share_ok": share <= MAX_GAME_SHARE,
            "new_category_ok": new_cat <= MAX_NEW_CATEGORY_PER_TICKET,
            "all_yes_props_prot": all(r["class5"] != "YES_PROP" for _, r in chosen),
            "no_ncaab": all(r["sport"] not in LIVE_EXCLUDED for _, r in chosen),
        },
        "leg_ids": [r["leg_id"] for _, r in chosen],
    }


def dabble16(pool: List[Tuple[Dict, Dict]]) -> Dict:
    """Exactly 16 legs, ranked by p_leg (no-vig or mid), one per player, at most 2 per game.

    Model edge is never a ranking input (CLA-194: model 3+ pp over implied hit 51.2%
    against 71.5% implied on 86 Dabble legs)."""
    cands = sorted(safest_per_player(pool), key=lambda t: -(t[1]["p_leg"] or 0))
    out: List[Tuple[Dict, Dict]] = []
    per_game: Dict[str, int] = {}
    for leg, row in cands:
        g = str(row["game_id"])
        if per_game.get(g, 0) >= 2:
            continue
        per_game[g] = per_game.get(g, 0) + 1
        out.append((leg, row))
        if len(out) == DABBLE_LEGS:
            break
    if len(out) != DABBLE_LEGS:
        return {"schema": "cla382.dabble_rule.v1", "ok": False, "legs": len(out),
                "reason": "fewer than 16 admissible legs: do not pad, wait or skip"}
    return {"schema": "cla382.dabble_rule.v1", "ok": True, "legs": 16,
            "p_all": _r(math.prod(r["p_leg"] for _, r in out), 5),
            "exp_miss": _r(sum(1 - r["p_leg"] for _, r in out), 2),
            "leg_ids": [r["leg_id"] for _, r in out]}


def load(path: str) -> List[Dict]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("admit")
    a.add_argument("--pool", required=True)
    a.add_argument("--floor", type=float, default=FLOOR_DEFAULT)
    b = sub.add_parser("ladder")
    b.add_argument("--pool", required=True)
    b.add_argument("--rungs", default="100,250,500,1000")
    b.add_argument("--rank", choices=["kappa", "mid"], default="kappa")
    b.add_argument("--no-only", action="store_true", default=True,
                   help="worked-example mode: NO ceilings only, as in W3")
    args = ap.parse_args(argv)
    legs = load(args.pool)
    rows = [(l, admit(l, getattr(args, "floor", FLOOR_DEFAULT))) for l in legs]
    if args.cmd == "admit":
        for _, r in rows:
            print(json.dumps(r, sort_keys=True))
        return 0
    pool = [(l, r) for l, r in rows if (not args.no_only or r["class5"] == "NO_PROP")]
    pool = [(l, r) for l, r in pool if (l.get("ask") or 1) <= 0.97]
    for m in [float(x) for x in args.rungs.split(",")]:
        print(json.dumps(build_ticket(pool, m, rank=args.rank), sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
