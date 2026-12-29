"""CLA-416 prototype: receiver drop / contested / route-role post-mortem tagger and pre-bet lint.

STATUS: UNEXECUTED. python3 needed approval in the Claude Architect runner on Dec 27, 2026,
so this port was written against the jq programs in README.md and has not been run.
Before any use, run it against S/rec_legs_l8.jsonl and check that it reproduces
S/a2_miss_autopsy.json (cause counts) and the A5 rule cells.

Research/shadow only. It never places orders, never touches live code, and reads only
JSONL extracts. Blaine's research-only hold applies; none of the BLOCK verdicts below
is live until he approves it.

Shadow schema: cla416.rec_pm.v1 (one row per receiving leg), see SHADOW_FIELDS.
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from typing import Any, Dict, Iterable, List, Optional

SCHEMA = "cla416.rec_pm.v1"

# Flag cuts for season 2026, computed from 2023-2025 only (CLA-227 thresholds_wf.jsonl).
CUTS = {
    "WR": {"a67": 12.028, "a33": 9.44, "s10": 0.502, "c10": -0.07, "y67": 0.21, "r33": -0.023},
    "TE": {"a67": 7.415, "a33": 5.82, "s10": 0.474, "c10": -0.048, "y67": 0.25, "r33": -0.005},
}
RB_CATCH_RATE = 0.78          # default as-of catch rate for RBs (no twin row)
VOLUME_SHORT = 0.67           # targets <= 0.67 x as-of targets/game -> volume miss
VOLUME_SPIKE = 1.5            # targets >= 1.5 x as-of targets/game -> volume spike (NO miss)
CATCH_GAP = 1.0               # receptions vs targets x catch rate
PROT_YES_MIN_ASK = 0.96       # existing CLA-276/CLA-394 *PROT YES bar (pending approval)

SHADOW_FIELDS = [
    "schema", "slate_date", "combo", "ticker", "side", "series", "prot", "mk", "rung",
    "player_key", "team", "game", "pos", "ask", "timing",
    "flags",            # list of shadow tags: deep, shallow, part, lowrel, hiyac, lowcroe
    "tpg_asof",         # as-of targets per game (last 8 games strictly before the leg week)
    "l8_cushion",       # as-of L8 mean stat / rung
    "team_yes_stack",   # YES receiving floors from the same team-game on this ticket
    "verdicts",         # dict rule -> PASS | BLOCK | TAG | AUDIT_FAIL
    "outcome",          # hit | miss | void | null (post-mortem only)
    "cause",            # V_volume | C_catch | E_eff | Z_no_line | V_spike | C_catch_up | E_eff_up | hit
]


def receiver_flags(pos: Optional[str], tw: Optional[Dict[str, Any]]) -> Optional[Dict[str, bool]]:
    """As-of role flags. Shadow tags only; none moved hit rate in CLA-137/227/416."""
    c = CUTS.get(pos or "")
    if not c or not tw or not tw.get("ok"):
        return None
    snsh = tw.get("snsh")
    return {
        "deep": tw["adot"] >= c["a67"],
        "shallow": tw["adot"] <= c["a33"],
        "part": snsh is not None and snsh < c["s10"],
        "lowrel": tw["crel"] <= c["c10"],
        "hiyac": tw["yacoe"] >= c["y67"],
        "lowcroe": tw["croe"] <= c["r33"],
    }


def classify_outcome(leg: Dict[str, Any]) -> str:
    """Miss-cause class, matching jq pass A2 (README)."""
    o = leg.get("o")
    if o == "hit":
        return "hit"
    tw = leg.get("tw") or {}
    cr = tw.get("cr", RB_CATCH_RATE) if tw else RB_CATCH_RATE
    box = leg.get("box")
    b = box if box else {"tgt": 0, "rec": 0, "recy": 0}
    tp = leg.get("tpg")
    if leg.get("s") == "yes":
        if box is None:
            return "Z_no_line"
        if tp is not None and b["tgt"] <= VOLUME_SHORT * tp:
            return "V_volume"
        if (b["rec"] - b["tgt"] * cr) <= -CATCH_GAP:
            return "C_catch"
        return "E_eff"
    if tp is not None and b["tgt"] >= VOLUME_SPIKE * tp:
        return "V_spike"
    if (b["rec"] - b["tgt"] * cr) >= CATCH_GAP:
        return "C_catch_up"
    return "E_eff_up"


def ticket_verdicts(legs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Pre-bet lint for the receiving legs of one ticket.

    Order legs by ask (highest first) so the first leg per player / team keeps its place,
    matching jq pass A4.
    """
    ordered = sorted(legs, key=lambda l: -(l.get("ask") or 0.0))
    seen_player: set = set()
    team_yes: Dict[str, int] = defaultdict(int)
    out = []
    for leg in ordered:
        v: Dict[str, str] = {}
        is_yes = leg.get("s") == "yes"
        ask = leg.get("ask")
        # P0 (existing CLA-276/394): *PROT YES receiving below 96c.
        if is_yes and leg.get("prot"):
            v["P0_prot_yes_96"] = "BLOCK" if (ask is None or ask < PROT_YES_MIN_ASK) else "PASS"
        # P1: receiving legs must be pre-game (CLA-407 in-play finding; 0.70 vs ask 0.846 here).
        v["P1_pregame_only"] = "PASS" if leg.get("timing") == "PRE" else "BLOCK"
        # P2: one leg per player per ticket (CLA-314/407; same-player co-miss 0.55-0.66).
        u = leg.get("u")
        v["P2_one_per_player"] = "BLOCK" if u in seen_player else "PASS"
        seen_player.add(u)
        # P3: audit - every leg needs a recorded pre-bet ask (122 of 472 graded ticket-legs had none).
        v["P3_prebet_ask_recorded"] = "PASS" if ask is not None else "AUDIT_FAIL"
        # T1: team stack tag (descriptive; historical teammate phi 0.02-0.05).
        key = f"{leg.get('g')}|{leg.get('team')}"
        if is_yes:
            team_yes[key] += 1
        v["T1_team_yes_stack"] = "TAG" if is_yes and team_yes[key] >= 2 else "PASS"
        # T2: role / catch flags are tags only (null on 90%+ legs in CLA-137/227).
        flags = receiver_flags(leg.get("pos"), leg.get("tw"))
        v["T2_role_flags"] = "TAG" if flags and any(flags.values()) else "PASS"
        l8 = leg.get("l8") or {}
        out.append({
            "schema": SCHEMA,
            "slate_date": leg.get("d"),
            "combo": leg.get("combo"),
            "ticker": leg.get("t"),
            "side": leg.get("s"),
            "series": leg.get("ser"),
            "prot": bool(leg.get("prot")),
            "mk": leg.get("mk"),
            "rung": leg.get("rung"),
            "player_key": u,
            "team": leg.get("team"),
            "game": leg.get("g"),
            "pos": leg.get("pos"),
            "ask": ask,
            "timing": leg.get("timing"),
            "flags": sorted(k for k, x in (flags or {}).items() if x),
            "tpg_asof": leg.get("tpg"),
            "l8_cushion": l8.get("cush"),
            "team_yes_stack": team_yes[key] if is_yes else 0,
            "verdicts": v,
            "outcome": leg.get("o"),
            "cause": classify_outcome(leg) if leg.get("o") in ("hit", "miss") else None,
        })
    return out


def rule_cell(rows: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """Hit rate, mean ask, Brier vs ask and game-clustered SE of (hit - ask), as in A5."""
    rows = [r for r in rows if r.get("ask") is not None and r.get("o") in ("hit", "miss")]
    if not rows:
        return {"n": 0}
    by_g: Dict[str, List[float]] = defaultdict(list)
    for r in rows:
        by_g[r["g"]].append((1.0 if r["o"] == "hit" else 0.0) - r["ask"])
    n = len(rows)
    m = sum(sum(v) for v in by_g.values()) / n
    G = len(by_g)
    ss = sum((sum(v) - len(v) * m) ** 2 for v in by_g.values())
    se = math.sqrt(ss * G / max(G - 1, 1)) / n
    hits = sum(1 for r in rows if r["o"] == "hit")
    return {
        "n": n, "hits": hits, "hr": round(hits / n, 3),
        "mask": round(sum(r["ask"] for r in rows) / n, 3),
        "brier": round(sum(((1.0 if r["o"] == "hit" else 0.0) - r["ask"]) ** 2 for r in rows) / n, 4),
        "gap": round(m, 3), "se": round(se, 3), "games": G,
    }


def main(path: str) -> None:
    legs = [json.loads(line) for line in open(path) if line.strip()]
    by_ticket: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for leg in legs:
        by_ticket[leg["combo"]].append(leg)
    for combo in sorted(by_ticket):
        for row in ticket_verdicts(by_ticket[combo]):
            print(json.dumps(row, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1])
