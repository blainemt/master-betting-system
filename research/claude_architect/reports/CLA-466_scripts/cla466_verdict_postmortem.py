#!/usr/bin/env python3
"""CLA-466 Verdict post-mortem: shadow lint and miss attribution (research prototype).

NOT EXECUTED in the CLA-466 runner (Python is refused there). The logic mirrors the
inline jq passes p3, p5, p8 and p12 saved beside this file. Pure functions only:
no network, no Kalshi calls, no database access, no writes outside --out.

Usage (shadow only):
    python3 cla466_verdict_postmortem.py --ticket ticket.json --out shadow.jsonl

Input ticket JSON:
    {"tk": str, "placed_ts": iso8601, "stake": float, "contracts": float,
     "legs": [{"m": ticker, "s": "yes"|"no", "a": ask, "b": bid, "cls": str,
               "sp": str, "start_utc": iso8601|null, "start_source": str,
               "y": 0|1|null}]}
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime

# Thresholds (fixed before the Dec 27+ holdout; see report section 6).
PROT_ASK_FLOOR = 0.96          # standing *PROT YES floor (CLA-394/CLA-452)
MIN_ASK = 0.80                 # standing min leg ask
EARLY_HOURS = 12.0             # "early" placement flag (informational only)
EFF_WARN = 0.80                # credit share below which the rung is lottery-priced
ASK_PRODUCT_WARN = 0.04        # 25x at the ask
DABBLE_MIN_P = 0.92            # Dabble per-leg floor (D3)
DABBLE_LEGS = 16               # Dabble slips are always exactly 16 legs


def fee_stripped_price(c: float) -> float:
    """Invert all-in cost per contract c = P + 0.07 P (1 - P) (CLA-187 tk.jsonl)."""
    return (1.07 - math.sqrt(1.1449 - 0.28 * c)) / 0.14


def hours_to_start(placed_ts: str, start_utc: str | None) -> float | None:
    if not start_utc:
        return None
    t0 = datetime.fromisoformat(placed_ts)
    t1 = datetime.fromisoformat(start_utc.replace("Z", "+00:00"))
    return (t1 - t0).total_seconds() / 3600.0


def standing_veto(leg: dict) -> str | None:
    """Return the standing-order veto a leg breaks, or None."""
    if leg["sp"] in ("cbb", "ncaab"):
        return "NCAAB_LIVE_EXCLUDED"
    if leg["cls"] == "YES_PROP":
        return "UNPROTECTED_YES_PROP"
    if leg["cls"] == "PROT_YES" and leg["a"] < PROT_ASK_FLOOR:
        return "PROT_YES_UNDER_96C"
    if leg["cls"] == "NO_CEIL_PLAYER":
        return "PLAYER_NO_CEILING"
    if leg["a"] < MIN_ASK:
        return "ASK_UNDER_80C"
    return None


def lint_ticket(t: dict) -> dict:
    legs = t["legs"]
    rows = []
    for leg in legs:
        h = hours_to_start(t["placed_ts"], leg.get("start_utc"))
        flags = []
        if h is None or leg.get("start_source") in (None, "", "unreliable"):
            flags.append("START_UNVERIFIED")
        elif h < 0:
            flags.append("IN_PLAY_AT_PLACEMENT")
        elif h >= EARLY_HOURS:
            flags.append("EARLY_12H")
        veto = standing_veto(leg)
        mid = (leg["a"] + leg["b"]) / 2 if leg.get("b") is not None else leg["a"]
        rows.append({"m": leg["m"], "s": leg["s"], "a": leg["a"], "mid": round(mid, 4),
                     "cls": leg["cls"], "sp": leg["sp"], "hrs": None if h is None else round(h, 2),
                     "flags": flags, "standing_veto": veto, "y": leg.get("y")})
    A = math.prod(r["a"] for r in rows)
    Pm = math.prod(r["mid"] for r in rows)
    c = t["stake"] / t["contracts"] if t.get("contracts") else None
    P = fee_stripped_price(c) if c else None
    eff = (A / P) if P else None
    verdict = "OK"
    if any("IN_PLAY_AT_PLACEMENT" in r["flags"] or "START_UNVERIFIED" in r["flags"] for r in rows):
        verdict = "BLOCK_PREGAME_HYGIENE"
    elif any(r["standing_veto"] for r in rows):
        verdict = "BLOCK_STANDING_VETO"
    elif A < ASK_PRODUCT_WARN or (eff is not None and eff < EFF_WARN):
        verdict = "LOTTERY_PRICED"
    return {"tk": t["tk"], "n": len(rows), "A": A, "P_mid": Pm, "P_paid": P,
            "credit_share": eff, "posted_mult": (1 / P) if P else None,
            "markup_drag_usd": (t["stake"] * (1 - eff)) if eff is not None else None,
            "verdict": verdict, "legs": rows}


def attribute_misses(lint: dict) -> dict:
    """Post-mortem: classify every miss; rescue if all misses carry a removable tag."""
    misses = [r for r in lint["legs"] if r["y"] == 0]
    causes = []
    for r in misses:
        if r["standing_veto"]:
            causes.append(r["standing_veto"])
        elif "IN_PLAY_AT_PLACEMENT" in r["flags"]:
            causes.append("IN_PLAY")
        elif "EARLY_12H" in r["flags"]:
            causes.append("EARLY_12H")
        else:
            causes.append("COMPLIANT_MISS")
    keep = [r for r in lint["legs"] if not r["standing_veto"]]
    drop = [r for r in lint["legs"] if r["standing_veto"]]
    a_keep = math.prod(r["a"] for r in keep) if keep else 1.0
    a_drop = math.prod(r["a"] for r in drop) if drop else 1.0
    rescued = bool(misses) and all(c != "COMPLIANT_MISS" and c not in ("IN_PLAY", "EARLY_12H") for c in causes)
    return {"tk": lint["tk"], "n_miss": len(misses), "causes": causes,
            "rescued_by_standing": rescued,
            "null_rescue_prob": a_keep * (1 - a_drop),   # ask-calibrated null (CLA-456 method)
            "passed_winners": sum(1 for r in drop if r["y"] == 1)}


def dabble_check(legs: list[dict]) -> dict:
    ps = [l["p"] for l in legs]
    return {"n": len(ps), "n_ok": len(ps) == DABBLE_LEGS, "p_all": math.prod(ps),
            "exp_miss": sum(1 - p for p in ps), "min_p": min(ps),
            "below_floor": [l.get("key") for l in legs if l["p"] < DABBLE_MIN_P]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticket", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    with open(a.ticket) as f:
        t = json.load(f)
    lint = lint_ticket(t)
    row = {"schema": "cla466_shadow_v1", "lint": lint}
    if all(l.get("y") is not None for l in t["legs"]):
        row["postmortem"] = attribute_misses(lint)
    with open(a.out, "a") as f:
        f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
