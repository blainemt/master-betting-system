"""cla692.source_status.v2 row function (research prototype, NOT executed).

python3 was refused in the CLA-692 runner session, so this port was not run.
The executed reference is the inline jq program in README.md (stage V2), whose
output is shadow_v2_dec03_26.jsonl. A port test should reproduce that file's
action counts on a692.jsonl rows with ask 0.90-0.99:
PASS 10,423 / DROP_MID_BELOW_FLOOR 2,032 / BLOCK_ONESIDED 121.

Read-only: no network, no database, no order placement.
"""
from __future__ import annotations

import json
import sys
from typing import Optional

SCHEMA = "cla692.source_status.v2"
FLOOR = 0.90
ONE_SIDED_BID = 0.30
WIDE = 0.0501
PROT_SAFE_ASK = 0.96
START_BLOCK_MIN = 2.0


def leg_status(row: dict, floor: float = FLOOR,
               min_to_start: Optional[float] = None,
               is_yes_prop: bool = False, is_prot: bool = False) -> dict:
    """Return one v2 shadow record for a leg quote at T_refresh.

    row needs ask1/bid1 (a1/b1) and optionally a0 (pool ask), age, lead1, nq, y.
    """
    ask = row.get("a1", row.get("ask"))
    bid = row.get("b1", row.get("bid"))
    pool_ask = row.get("a0")
    one_sided = bid is None or bid < ONE_SIDED_BID
    mid = None if ask is None or bid is None else (ask + bid) / 2.0
    checks = []
    if one_sided:
        action = "BLOCK_ONESIDED"
    elif mid < floor:
        action = "DROP_MID_BELOW_FLOOR" if ask >= floor else "BELOW_FLOOR"
    else:
        action = "PASS"
    # G1 compliance (pregame tickets only)
    if action == "PASS" and min_to_start is not None and min_to_start <= START_BLOCK_MIN:
        action = "BLOCK"
        checks.append({"gate": "G1_phase", "action": "BLOCK", "why": "game started"})
    # G6 standing order and Protected Picks floor flag
    if action == "PASS" and is_yes_prop:
        if not is_prot:
            action = "BLOCK"
            checks.append({"gate": "G6_prot", "action": "BLOCK", "why": "YES prop without *PROT"})
        elif ask < PROT_SAFE_ASK:
            action = "FLAG"
            checks.append({"gate": "G6_prot", "action": "FLAG",
                           "why": "*PROT YES under 96c: switch player, never a tighter rung"})
    drift_c = None if pool_ask is None or ask is None else round(100 * (ask - pool_ask))
    return {
        "schema": SCHEMA,
        "leg": row.get("l"), "sport": row.get("s"), "cls": row.get("cl"),
        "game": row.get("g"), "date": row.get("d"),
        "ask": ask, "bid": bid,
        "width_c": None if ask is None or bid is None else round(100 * (ask - bid)),
        "one_sided": one_sided,
        "wide": (ask - bid) > WIDE if ask is not None and bid is not None else None,
        "mid": mid,
        "leg_p": None if one_sided else mid,
        "floor": floor, "floor_basis": "mid",
        "drift_c": drift_c,
        "drift_note": "REQUOTE_ABSORBED" if drift_c is not None and drift_c <= -4 else None,
        "tel": {"model_age_min": row.get("age"), "last_quote_lead_min": row.get("lead1"),
                "n_quotes": row.get("nq")},
        "checks": checks,
        "action": action,
        "y": row.get("y"),
    }


def main(path: str) -> None:
    counts: dict = {}
    with open(path) as fh:
        for line in fh:
            r = json.loads(line)
            a1 = r.get("a1")
            if a1 is None or not (0.90 <= a1 <= 0.99):
                continue
            act = leg_status(r)["action"]
            counts[act] = counts.get(act, 0) + 1
    print(json.dumps(counts, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1])
