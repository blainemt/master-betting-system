"""CLA-455 shadow gate: should the builder add one more leg to this ticket?

Research prototype only. NOT executed in the research runner (python3 needs
approval there); the reference numbers in the report come from the inline jq
programs listed in README.md. Reads nothing, writes nothing, places nothing.

Usage (offline, on a dict-based ticket):
    from cla455_marginal_add_gate import evaluate_add
    rec = evaluate_add(ticket_legs, candidate, f_floor=0.0016)
"""
from __future__ import annotations

import math
from collections import Counter

SCHEMA = "cla455.marginal_add.v1"

# Pre-registered thresholds (none fitted on December data; see report section 6).
MIN_ASK = 0.80                 # V1: placer default floor
YES_PROP_MIN_ASK = 0.96        # V4: *PROT / YES player prop floor (CLA-276/296/394)
CREDIT_MIN = 0.60              # CLA-266 size label
GAME_SHARE_MAX = 0.50          # G-B: top game share on tickets of 11+ legs
GAME_LEGS_MAX = 10             # G-B: legs from one game
LENGTH_CALIBRATED_MAX = 10     # G-C: compliant legs before the ask product stops being honest

# December 1-25 realized/expected survival of compliant prefixes (report table 5).
LENGTH_RATIO = {5: 1.13, 10: 1.09, 20: 0.93, 40: 0.38}

PLAYER_YES_CLASSES = {"PROT_YES", "PLAYER_YES_STD", "YES_PROP"}
PLAYER_NO_CLASSES = {"PLAYER_NO", "NO_CEIL"}


def _prod(xs):
    out = 1.0
    for x in xs:
        out *= x
    return out


def game_key(leg: dict) -> str:
    if leg.get("g"):
        return str(leg["g"])
    # KXNBAPTS-26DEC26PHXDAL-...  -> 26DEC26PHXDAL
    parts = str(leg["ticker"]).split("-")
    return parts[1] if len(parts) > 1 else parts[0]


def vetoes(leg: dict) -> list[str]:
    """Standing-order and research vetoes, all BLOCK (not WARN)."""
    out = []
    ask = float(leg["ask"])
    cls = leg.get("cls", "")
    sport = str(leg.get("sport", "")).lower()
    if ask < MIN_ASK:
        out.append("V1_ASK_LT_80")
    if sport in {"cbb", "ncaab"}:
        out.append("V2_NCAAB")
    if cls in PLAYER_NO_CLASSES:
        out.append("V3_PLAYER_NO_CEILING")
    if cls == "PLAYER_YES_STD":
        out.append("V5_YES_PROP_NOT_PROT")
    if cls in PLAYER_YES_CLASSES and ask < YES_PROP_MIN_ASK:
        out.append("V4_YES_PROP_LT_96")
    return out


def evaluate_add(ticket_legs: list[dict], candidate: dict, f_floor: float = 0.0016) -> dict:
    """Return one shadow record for adding `candidate` to `ticket_legs`.

    Each leg: {"ticker", "side", "ask", "cls", "sport", "g" (optional)}.
    f_floor: walk-forward dollar floor per contract (CLA-266; median of
    earlier days' paid price minus product of asks, 20x+ tickets only).
    """
    a = float(candidate["ask"])
    A = _prod(float(l["ask"]) for l in ticket_legs)  # product before the add
    credit = A / (A + f_floor) if A + f_floor > 0 else 0.0
    breakeven = (A * a + f_floor) / (A + f_floor)
    after = ticket_legs + [candidate]
    n_after = len(after)
    games = Counter(game_key(l) for l in after)
    top_game, top_n = games.most_common(1)[0]
    share = top_n / n_after

    blocks = vetoes(candidate)
    if top_n > GAME_LEGS_MAX:
        blocks.append("GB_GAME_LEGS_GT_10")
    if n_after >= 11 and share > GAME_SHARE_MAX:
        blocks.append("GB_TOP_GAME_SHARE_GT_50")

    labels = []
    if credit < CREDIT_MIN:
        labels.append("ADD_INEFFICIENT")
    n_compliant = sum(1 for l in after if not vetoes(l))
    if n_compliant > LENGTH_CALIBRATED_MAX:
        labels.append("UNCALIBRATED_LENGTH")
    bucket = next(k for k in sorted(LENGTH_RATIO) if n_after <= k or k == 40)
    surv_ask = A * a

    return {
        "schema": SCHEMA,
        "candidate": f'{candidate["ticker"]}:{candidate.get("side", "yes")}',
        "ask": a,
        "cls": candidate.get("cls"),
        "n_before": len(ticket_legs),
        "n_after": n_after,
        "posted_before": round(1 / A, 4) if A > 0 else None,
        "posted_after": round(1 / (A * a), 4) if A * a > 0 else None,
        "credit_hat": round(credit, 4),
        "breakeven_p": round(breakeven, 4),
        "top_game": top_game,
        "top_game_legs": top_n,
        "top_game_share": round(share, 4),
        "surv_ask_after": round(surv_ask, 6),
        "surv_shadow_after": round(surv_ask * LENGTH_RATIO[bucket], 6),
        "blocks": blocks,
        "labels": labels,
        "decision": "BLOCK" if blocks else ("ADD_LABELLED" if labels else "ADD_OK"),
        "promoted": False,
    }


if __name__ == "__main__":
    demo = [
        {"ticker": "KXNHLTOTAL-26DEC26VANCGY-7", "side": "no", "ask": 0.92, "cls": "TAIL_NO", "sport": "nhl"},
        {"ticker": "KXNBAPTSPROT-26DEC26DETCHI-DETCCUNNINGHAM2-15", "side": "yes", "ask": 0.97, "cls": "PROT_YES", "sport": "nba"},
    ]
    cand = {"ticker": "KXNBA3PTPROT-26DEC26MEMLAC-MEMCCOWARD23-3", "side": "yes", "ask": 0.84, "cls": "PROT_YES", "sport": "nba"}
    rec = evaluate_add(demo, cand)
    assert rec["decision"] == "BLOCK" and "V4_YES_PROP_LT_96" in rec["blocks"], rec
    assert math.isclose(rec["posted_before"], 1 / (0.92 * 0.97), rel_tol=1e-3)
    print(rec)
