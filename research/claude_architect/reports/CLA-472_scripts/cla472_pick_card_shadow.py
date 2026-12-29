#!/usr/bin/env python3
"""CLA-472 shadow pick-card + ticket-card writer (research only, no orders, no network).

Reads a quote-only candidate pool (default: data/prewarm_pool/placer_compat_pool.json),
builds one `cla472.pick_card.v1` row per leg and one `cla472.ticket_card.v1` row per
candidate ticket, and writes JSONL beside this script. It never places, never calls
Kalshi, never reads results, and never touches production files.

Rules encoded (see report section 7):
  G1 placement: a YES player prop must be the *PROT contract (deep link = placement ticker).
  G2 floor: protected YES card_p must be >= 0.96 (card_p = mid if width <= 4c, else ask-1c;
     protected quotes under 96c are cut by 6c).
  G3 no NCAAB legs on live tickets; core 6 sports only.
  G4 player NO ceilings: display-only (no slot).
  D1 light, grade, edge: display only, never used to rank or veto.
  T1 ticket worst-acceptable multiple: posted multiple must be >= 0.70 / prod(card_p),
     i.e. ev_ratio = posted * prod(card_p) >= 0.70; below that the ticket is BLOCK.
  T2 legs-needed display: legs needed to reach the target multiple at the slate's mean card_p.

Usage:
  python3 cla472_pick_card_shadow.py [--pool PATH] [--out-dir DIR] [--target-mult 50]
  python3 cla472_pick_card_shadow.py --selftest
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_POOL = "/workspace/master-betting/data/prewarm_pool/placer_compat_pool.json"
CORE6 = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
LIVE_OK = CORE6 - {"NCAAB"}
EV_RATIO_MIN = 0.70
PROT_FLOOR = 0.96
HAIRCUT = 0.06
TIGHT_C = 4


def fee(p: float) -> float:
    return 0.07 * p * (1 - p)


def max_ask_c(card_p: float):
    best = None
    for c in range(1, 100):
        p = c / 100
        if p + fee(p) <= card_p + 1e-12:
            best = c
    return best


def classify(leg: dict) -> str:
    series = (leg.get("series") or leg.get("ticker", "").split("-")[0]).upper()
    side = (leg.get("side") or "yes").lower()
    game = re.search(r"(GAME|SPREAD|TOTAL|WINMARGIN|1H|1Q)$", series) is not None
    if series.endswith("PROT"):
        return "PROT_YES" if side == "yes" else "PROT_NO"
    if game:
        return "GAME_YES" if side == "yes" else "GAME_NO"
    return "STD_YES" if side == "yes" else "NO_CEIL"


def build_card(leg: dict) -> dict:
    sport = (leg.get("sport") or "").upper()
    if sport == "CBB":
        sport = "NCAAB"
    cls = classify(leg)
    a, b = leg.get("side_ask"), leg.get("side_bid")
    w = round((a - b) * 100) if (a is not None and b is not None and b > 0) else None
    if a is not None and w is not None and w <= TIGHT_C:
        anchor, src = (a + b) / 2, "mid"
    elif a is not None:
        anchor, src = a - 0.01, "ask_minus_1c"
    else:
        anchor, src = None, None
    card = None
    if anchor is not None:
        card = anchor - HAIRCUT if (cls == "PROT_YES" and anchor < PROT_FLOOR) else anchor
        card = round(card, 4)
    model = leg.get("model_p")
    flags = []
    if sport not in CORE6:
        flags.append("OUT_OF_SCOPE")
    if sport == "NCAAB":
        flags.append("NCAAB_NOT_LIVE")
    if cls == "STD_YES":
        flags.append("UNPROTECTED_YES_ROUTE_TO_PROT")
    if cls == "NO_CEIL":
        flags.append("NO_CEIL_DISPLAY_ONLY")
    if w is not None and w >= 5:
        flags.append("WIDE_QUOTE")
    if b is None or (b is not None and b <= 0):
        flags.append("ASK_ONLY")
    if cls == "PROT_YES" and anchor is not None and anchor < PROT_FLOOR:
        flags.append("PROT_UNDER_96")
    if leg.get("injury_status") not in (None, "", "Not listed"):
        flags.append("INJURY_LISTED")
    if model is not None and anchor is not None and model - anchor >= 0.05:
        flags.append("MODEL_OVER_MID_5PP_DISPLAY_ONLY")
    mx = max_ask_c(card) if card is not None else None
    ask_c = round(a * 100) if a is not None else None
    eligible = (
        sport in LIVE_OK
        and card is not None
        and (
            (cls == "PROT_YES" and anchor is not None and anchor >= PROT_FLOOR)
            or (cls in ("GAME_YES", "GAME_NO") and card >= 0.90)
        )
    )
    placement = leg.get("ticker")
    if cls == "STD_YES":
        parts = leg["ticker"].split("-")
        placement = parts[0] + "PROT-" + "-".join(parts[1:])
    return {
        "schema": "cla472.pick_card.v1", "shadow_only": True,
        "ticker": leg.get("ticker"), "side": leg.get("side", "yes"), "sport": sport, "cls": cls,
        "game_key": leg.get("game_key"), "player": leg.get("player"),
        "ask": a, "bid": b, "width_c": w, "anchor_p": round(anchor, 4) if anchor is not None else None,
        "p_src": src, "card_p": card, "model_p": model,
        "fair_c": round(card * 100) if card is not None else None, "max_ask_c": mx,
        "over_worst_c": (ask_c - mx) if (ask_c is not None and mx is not None) else None,
        "placement_ticker": placement, "prot_required": cls in ("STD_YES", "PROT_YES"),
        "slot_eligible": eligible, "flags": flags,
        "display_only": {"light": None, "grade_edge_pp": round(100 * (model - anchor), 1) if (model is not None and anchor is not None) else None},
    }


def ticket_card(cards: list, posted_mult=None, target_mult=None) -> dict:
    priced = [c for c in cards if c["card_p"] is not None]
    pc = math.prod(c["card_p"] for c in priced) if priced else None
    fair = (1 / pc) if pc else None
    pa = math.prod(c["ask"] for c in priced if c["ask"]) if priced else None
    worst_mult = (fair / EV_RATIO_MIN) if fair else None
    ev_ratio = (posted_mult * pc) if (posted_mult and pc) else None
    blocks = []
    if any(not c["slot_eligible"] for c in cards):
        blocks.append("INELIGIBLE_LEG")
    if any(c["sport"] == "NCAAB" for c in cards):
        blocks.append("NCAAB_LEG")
    if posted_mult is None:
        blocks.append("NO_POSTED_MULT_YET")
    elif ev_ratio is not None and ev_ratio < EV_RATIO_MIN:
        blocks.append("BELOW_WORST_ACCEPTABLE_MULT")
    mean_p = (sum(c["card_p"] for c in priced) / len(priced)) if priced else None
    legs_needed = (math.ceil(math.log(target_mult) / -math.log(mean_p)) if (target_mult and mean_p and mean_p < 1) else None)
    return {
        "schema": "cla472.ticket_card.v1", "shadow_only": True, "n_legs": len(cards),
        "p_clean_card_indep": round(pc, 6) if pc else None,
        "fair_mult": round(fair, 3) if fair else None, "ask_mult": round(1 / pa, 3) if pa else None,
        "worst_acceptable_mult": round(worst_mult, 3) if worst_mult else None,
        "posted_mult": posted_mult, "ev_ratio": round(ev_ratio, 4) if ev_ratio else None,
        "target_mult": target_mult, "legs_needed_at_mean_card_p": legs_needed,
        "verdict": "BLOCK" if [b for b in blocks if b != "NO_POSTED_MULT_YET"] else ("PENDING_RFQ" if posted_mult is None else "PASS"),
        "blocks": blocks, "tickers": [c["placement_ticker"] for c in cards],
    }


def pick_slots(cards: list, max_per_game: int = 3) -> list:
    """Rank eligible cards by card_p; one leg per player; at most 3 per game.
    If a player's safest rung is capped elsewhere the caller removes the player (switch player),
    never a tighter rung of the same player."""
    out, seen_player, per_game = [], set(), {}
    for c in sorted([c for c in cards if c["slot_eligible"]], key=lambda c: -c["card_p"]):
        pk = (c.get("player") or c["ticker"]).lower()
        if pk in seen_player:
            continue
        g = c.get("game_key")
        if per_game.get(g, 0) >= max_per_game:
            continue
        out.append(c)
        seen_player.add(pk)
        per_game[g] = per_game.get(g, 0) + 1
    return out


def selftest() -> None:
    legs = [
        {"ticker": "KXNBAREBPROT-26DEC28AAABBB-AAAX1-2", "side": "yes", "sport": "NBA", "series": "KXNBAREBPROT", "side_ask": 0.98, "side_bid": 0.96, "game_key": "G1", "player": "X"},
        {"ticker": "KXNBAPTSPROT-26DEC28AAABBB-AAAY2-10", "side": "yes", "sport": "NBA", "series": "KXNBAPTSPROT", "side_ask": 0.94, "side_bid": 0.92, "game_key": "G1", "player": "Y"},
        {"ticker": "KXNBAAST-26DEC28AAABBB-AAAZ3-2", "side": "yes", "sport": "NBA", "series": "KXNBAAST", "side_ask": 0.97, "side_bid": 0.96, "game_key": "G1", "player": "Z"},
        {"ticker": "KXNCAAMBTOTAL-26DEC28CCCDDD-150", "side": "no", "sport": "NCAAB", "series": "KXNCAAMBTOTAL", "side_ask": 0.95, "side_bid": 0.93, "game_key": "G2"},
    ]
    c = [build_card(l) for l in legs]
    assert c[0]["slot_eligible"] and c[0]["card_p"] == 0.97, c[0]
    assert not c[1]["slot_eligible"] and abs(c[1]["card_p"] - 0.87) < 1e-9 and "PROT_UNDER_96" in c[1]["flags"], c[1]
    assert c[2]["placement_ticker"] == "KXNBAASTPROT-26DEC28AAABBB-AAAZ3-2" and not c[2]["slot_eligible"], c[2]
    assert "NCAAB_NOT_LIVE" in c[3]["flags"] and not c[3]["slot_eligible"], c[3]
    t = ticket_card([c[0]], posted_mult=1.0)
    assert t["verdict"] == "PASS" and abs(t["ev_ratio"] - 0.97) < 1e-9, t
    t2 = ticket_card([c[0], c[1]], posted_mult=1.1)
    assert t2["verdict"] == "BLOCK" and "INELIGIBLE_LEG" in t2["blocks"], t2
    t3 = ticket_card([c[0]], posted_mult=0.6)
    assert "BELOW_WORST_ACCEPTABLE_MULT" in t3["blocks"], t3
    assert max_ask_c(0.97) == 96
    print("selftest ok")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", default=DEFAULT_POOL)
    ap.add_argument("--out-dir", default=HERE)
    ap.add_argument("--target-mult", type=float, default=50.0)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return 0
    with open(args.pool) as fh:
        pool = json.load(fh)
    legs = pool["legs"] if isinstance(pool, dict) else pool
    cards = [build_card(l) for l in legs if isinstance(l, dict) and l.get("ticker")]
    slots = pick_slots(cards)
    stamp = (pool.get("generated_pt") if isinstance(pool, dict) else None) or datetime.now(timezone.utc).isoformat()
    tc = ticket_card(slots, posted_mult=None, target_mult=args.target_mult) if slots else None
    with open(os.path.join(args.out_dir, "shadow_cards.jsonl"), "w") as fh:
        for c in cards:
            fh.write(json.dumps(dict(c, pool_generated=stamp)) + "\n")
    with open(os.path.join(args.out_dir, "shadow_ticket.json"), "w") as fh:
        json.dump({"pool_generated": stamp, "slots": [s["placement_ticker"] for s in slots], "ticket_card": tc}, fh, indent=1)
    summ = {"pool_generated": stamp, "cards": len(cards), "eligible": sum(c["slot_eligible"] for c in cards),
            "slots": len(slots), "ticket": tc and {k: tc[k] for k in ("n_legs", "p_clean_card_indep", "fair_mult", "worst_acceptable_mult", "legs_needed_at_mean_card_p", "verdict")},
            "flags": {}}
    for c in cards:
        for f in c["flags"]:
            summ["flags"][f] = summ["flags"].get(f, 0) + 1
    print(json.dumps(summ, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
