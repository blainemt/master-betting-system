#!/usr/bin/env python3
"""CLA-415 NFL-10 (yards before contact) post-mortem lint and shadow tiering.

Research prototype. NOT EXECUTED in the session that wrote it (python3 was refused
in the parallel runner); the reference outputs are the jq results in
../cla-415_failure_mode_and_post_mortem_review_yards_before_contact.md.

Shadow only: never imported by production code, never changes stakes, never places
orders, no network, no database. Reads JSONL files passed on the command line.

Usage:
    python3 nfl10_postmortem_lint.py counterfactuals rush_ticket_legs.jsonl
    python3 nfl10_postmortem_lint.py shadow candidates.jsonl > shadow.jsonl

First-run acceptance check (must match the report, section 4):
    R4 legs 141 / misses 47, R5 legs 117 / misses 31, R7 legs 76 / misses 19,
    R10 legs 28 / misses 13; saved tickets 1, 0, 0, 0.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from typing import Callable, Dict, Iterable, List, Optional

SCHEMA = "cla415.nfl10_postmortem.v1"
NX_LOW, NX_HIGH = 3.31, 3.83          # frozen 2022-2025 terciles (CLA-321)
STUFF_VETO, STUFF_CLEAN = 0.20, 0.15
DOG_SPREAD = -3.5                     # team spread <= -3.5 means 3.5+ point underdog
MIN_NX_CARRIES, MIN_SEASON_CARRIES = 30, 30
SHIFT = {"clean": 0.06, "mid": -0.01, "veto": -0.05}   # version v1, section 10.2
SLATE_RUSH_NO_CAP = 3


# ---------------------------------------------------------------- features (section 9)
def nx8(window: List[dict]) -> Optional[float]:
    """window: last <=8 same-season games, each {car, ry, r10, r20}; r10 includes r20."""
    car = sum(g["car"] for g in window)
    if car < MIN_NX_CARRIES:
        return None
    r10 = sum(g["r10"] for g in window)
    r20 = sum(g["r20"] for g in window)
    ry = sum(g["ry"] for g in window)
    return (ry - 10 * (r10 - r20) - 20 * r20) / max(car - r10, 1)


def eff_bucket(nx: Optional[float]) -> str:
    if nx is None:
        return "thin"
    if nx < NX_LOW:
        return "low"
    if nx < NX_HIGH:
        return "mid"
    return "high"


def cell(nx: Optional[float], team_spread: Optional[float]) -> Optional[str]:
    if team_spread is None:
        return None
    e = eff_bucket(nx)
    return ("L" if e == "low" else "N") + ("D" if team_spread <= DOG_SPREAD else "N")


def ybc_tier(nx: Optional[float], stuff: Optional[float], season_carries: Optional[int],
             team_spread: Optional[float]) -> str:
    c = cell(nx, team_spread)
    st_ok = stuff is not None and (season_carries or 0) >= MIN_SEASON_CARRIES
    if (st_ok and stuff >= STUFF_VETO) or c == "LD":
        return "veto"
    if st_ok and stuff < STUFF_CLEAN and c == "NN":
        return "clean"
    return "mid"


def floor_rung(rungs: List[int], probs: List[float], floor: float = 0.85) -> Optional[int]:
    best = None
    for k, p in zip(rungs, probs):
        if p >= floor and (best is None or k > best):
            best = k
    return best


def clamp(x: float, lo: float = 0.5, hi: float = 0.995) -> float:
    return lo if x < lo else hi if x > hi else x


# ---------------------------------------------------------------- lint (section 10.1)
def is_rush(leg: dict) -> bool:
    return str(leg.get("t") or leg.get("ticker") or "").startswith("KXNFLRSHYDS")


def is_prot(leg: dict) -> bool:
    t = str(leg.get("t") or leg.get("ticker") or "")
    return t.split("-")[0].endswith("PROT")


def threshold(leg: dict) -> Optional[int]:
    if leg.get("thr") is not None:
        return int(leg["thr"])
    try:
        return int(str(leg.get("t") or leg.get("ticker")).split("-")[-1])
    except (ValueError, TypeError):
        return None


def lint_leg(leg: dict, floor_rung_for_player: Optional[int] = None,
             team_ml_yes_on_ticket: bool = False) -> List[str]:
    codes: List[str] = []
    if not is_rush(leg):
        return codes
    side = (leg.get("s") or leg.get("side") or "yes").lower()
    if side == "no":
        codes.append("R5_player_no_ceiling")
    if side == "yes" and not is_prot(leg):
        codes.append("R4_rush_yes_not_prot")
    thr = threshold(leg)
    if side == "yes" and thr is not None:
        limit = floor_rung_for_player if floor_rung_for_player is not None else 39
        if thr > limit:
            codes.append("R7_rush_yes_above_floor_rung")
    if side == "yes" and team_ml_yes_on_ticket:
        codes.append("F6_script_double_count")
    return codes


def slate_rush_no_warning(open_legs: Iterable[dict]) -> bool:
    n = sum(1 for l in open_legs if is_rush(l) and (l.get("s") or l.get("side")) == "no")
    return n > SLATE_RUSH_NO_CAP


# ---------------------------------------------------------------- counterfactuals (section 4)
RULES: Dict[str, Callable[[dict], bool]] = {
    "R0_all_rush": lambda l: True,
    "R1_low_eff_yes": lambda l: l["s"] == "yes" and l.get("eff") == "low",
    "R2_LD_cell_yes": lambda l: l["s"] == "yes" and l.get("cell") == "LD",
    "R3_dog35_yes": lambda l: l["s"] == "yes" and l.get("fav") is not None and l["fav"] <= -3.5,
    "R4_std_series_yes": lambda l: l["s"] == "yes" and not l.get("prot"),
    "R5_rush_no_ceiling": lambda l: l["s"] == "no",
    "R6_live_rush": lambda l: l.get("timing") == "LIVE",
    "R7_yes_rung40plus": lambda l: l["s"] == "yes" and (l.get("thr") or 0) >= 40,
    "R8_yes_ask_u85": lambda l: l["s"] == "yes" and l.get("ask") is not None and l["ask"] < 0.85,
    "R9_prot_yes_u96": lambda l: l["s"] == "yes" and l.get("prot") and l.get("ask") is not None and l["ask"] < 0.96,
    "R10_stuff20_yes": lambda l: l["s"] == "yes" and l.get("st") is not None and l["st"] >= 0.20,
    "R11_low_or_dog_yes": lambda l: l["s"] == "yes" and (l.get("eff") == "low" or (l.get("fav") is not None and l["fav"] <= -3.5)),
    "R12_no_on_high_eff": lambda l: l["s"] == "no" and l.get("eff") == "high",
}


def counterfactuals(rows: List[dict]) -> List[dict]:
    """rows: rush_ticket_legs.jsonl (all legs of every ticket that has a rushing leg)."""
    graded = [r for r in rows if r.get("o") in ("hit", "miss")]
    by_ticket: Dict[str, List[dict]] = defaultdict(list)
    for r in graded:
        by_ticket[r["combo"]].append(r)
    out = []
    for name, rule in RULES.items():
        touched, legs, mi, hi, saved, one_from, costs = 0, 0, 0, 0, 0, 0, []
        for L in by_ticket.values():
            tnm = sum(1 for l in L if l["o"] == "miss")
            rm = [l for l in L if l.get("isr") and rule(l)]
            if not rm:
                continue
            touched += 1
            legs += len(rm)
            m = sum(1 for l in rm if l["o"] == "miss")
            mi += m
            hi += sum(1 for l in rm if l["o"] == "hit")
            if tnm > 0 and m == tnm:
                saved += 1
            if tnm - m == 1:
                one_from += 1
            c = 1.0
            for l in rm:
                if l.get("ask"):
                    c *= 1.0 / l["ask"]
            costs.append(c)
        costs.sort()
        out.append({"rule": name, "tickets": touched, "legs": legs, "misses_rm": mi,
                    "hits_rm": hi, "saved": saved, "one_from_save": one_from,
                    "med_mult_cost": round(costs[len(costs) // 2], 2) if costs else None})
    return out


# ---------------------------------------------------------------- shadow rows (section 10.3)
def shadow_row(c: dict) -> dict:
    """c: candidate with ticker, side, player, threshold, nx8, stuff_rate, season_carries,
    carries_window, team_spread, mid, ask, rungs, rung_probs, asof_utc, slate_date,
    event_code, team_ml_yes_on_ticket (optional)."""
    fr = floor_rung(c.get("rungs") or [], c.get("rung_probs") or [])
    tier = ybc_tier(c.get("nx8"), c.get("stuff_rate"), c.get("season_carries"), c.get("team_spread"))
    leg = {"ticker": c["ticker"], "side": c["side"], "thr": c.get("threshold")}
    lint = lint_leg(leg, fr, bool(c.get("team_ml_yes_on_ticket")))
    if any(x.startswith(("R4", "R5")) for x in lint):
        action = "BLOCK"
    elif c["side"] == "yes" and tier == "veto":
        action = "SWITCH_PLAYER"
    elif c["side"] == "yes" and tier == "clean":
        action = "PREFER"
    else:
        action = "NEUTRAL"
    mid = c.get("mid")
    return {
        "schema": SCHEMA, "asof_utc": c.get("asof_utc"), "slate_date": c.get("slate_date"),
        "event_code": c.get("event_code"), "ticker": c["ticker"], "side": c["side"],
        "series_prot": is_prot(leg), "player": c.get("player"), "threshold": c.get("threshold"),
        "floor_rung": fr, "nx8": c.get("nx8"), "stuff_rate": c.get("stuff_rate"),
        "carries_window": c.get("carries_window"), "season_carries": c.get("season_carries"),
        "eff_bucket": eff_bucket(c.get("nx8")), "cell": cell(c.get("nx8"), c.get("team_spread")),
        "ybc_tier": tier, "team_spread": c.get("team_spread"), "mid": mid, "ask": c.get("ask"),
        "shadow_p": None if mid is None else round(clamp(mid + SHIFT[tier]), 4),
        "lint": lint, "action": action, "mode": "shadow", "promoted": False,
        "stake_change_usd": 0.0, "outcome": None,
    }


def _read(path: str) -> List[dict]:
    with open(path) as f:
        return [json.loads(x) for x in f if x.strip()]


def main(argv: List[str]) -> int:
    if len(argv) != 3 or argv[1] not in ("counterfactuals", "shadow"):
        print(__doc__)
        return 2
    rows = _read(argv[2])
    if argv[1] == "counterfactuals":
        for r in counterfactuals(rows):
            print(json.dumps(r))
    else:
        for c in rows:
            print(json.dumps(shadow_row(c)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
