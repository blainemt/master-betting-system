#!/usr/bin/env python3
"""CLA-288 consumer adapters: how the parlay builder, the Dabble 16-leg builder and the pre-bet audit
read cla288.v1 shadow rows. SHADOW ONLY: every function returns annotations; none removes, adds or
re-prices a leg, and none touches an order path.

    python3 cla288_consumers.py --rows ladder_shadow_rows.jsonl --ticket ticket.json   (prints the audit)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Iterable, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla288_ext_queue_engine as E  # noqa: E402

DABBLE_LEGS = 16


def index_rows(rows: Iterable[dict]) -> dict:
    """{(ticker, side): row} for game_line_leg rows."""
    return {(r["ticker"], r["side"]): r for r in rows if r.get("row_type") == "game_line_leg"}


def parlay_builder_annotation(leg: dict, idx: dict) -> dict:
    """Per-leg annotation for the Kalshi parlay builder. Never changes the leg.

    `leg`: {"ticker", "side", "ask", "bid"?, "model_p"?}. The builder keeps ranking by the mid
    (CLA-204/265/274: the mid is the leg probability). The annotation only says whether the live
    formula's model_p is a misgrade for this rung, so a model_p gate can be audited.
    """
    r = idx.get((leg.get("ticker"), leg.get("side")))
    if r is None:
        return {"ticker": leg.get("ticker"), "cla288": None}
    model_p = leg.get("model_p")
    note = None
    if model_p is not None and r["engine_reliable"]:
        diff = round(100 * (model_p - r["p_engine"]), 2)
        if diff >= E.FLAG_GAP_PP:
            note = "model_p_above_engine"
        elif diff <= -E.FLAG_GAP_PP:
            note = "model_p_below_engine"
    return {"ticker": r["ticker"], "cla288": {
        "leg_class": r["leg_class"], "p_leg_shadow": r["p_leg_shadow"], "p_engine": r["p_engine"],
        "p_live_formula": r["p_live_formula"], "engine_reliable": r["engine_reliable"],
        "flags": r["flags"], "model_p_note": note, "shadow_stake_usd": 0.0}}


def dabble_annotation(slip_legs: list[dict]) -> dict:
    """Dabble slips are always exactly 16 legs and are placed by Blaine. The CLA-288 engine grades only
    Kalshi game-line rungs, so for Dabble it reports applicability and the slip-size rule only."""
    return {"n_legs": len(slip_legs), "size_ok": len(slip_legs) == DABBLE_LEGS,
            "cla288_applicable_legs": 0, "note": "no Dabble game-line ladder; engine not applied",
            "shadow_stake_usd": 0.0}


def prebet_audit(ticket_legs: list[dict], idx: dict, stake_usd: float,
                 protected_picks: bool, goalie_p: Optional[dict] = None) -> dict:
    """Pre-bet audit block for one Kalshi ticket.

    Checks the standing rules (Protected Picks on, *PROT on every YES player prop), adds the CLA-288
    game-line fields, the NHL opposing-starter tag, price bands and the ticket value at ask vs mid.
    """
    issues = []
    if not protected_picks:
        issues.append("protected_picks_off")
    per_leg = []
    for l in ticket_legs:
        t = l.get("ticker", "")
        is_player_prop = l.get("kind") == "player_prop"
        if is_player_prop and l.get("side") == "yes" and "PROT" not in t.upper():
            issues.append(f"yes_player_prop_without_PROT:{t}")
        ann = parlay_builder_annotation(l, idx)
        mid = l.get("mid")
        if mid is None and l.get("bid") is not None:
            mid = 0.5 * (l["ask"] + l["bid"])
        tag = None
        if goalie_p is not None and l.get("opp_team_nhlapi") and l.get("slate_date"):
            tag = E.goalie_start_bucket(goalie_p.get((l["slate_date"], l["opp_team_nhlapi"])))
        per_leg.append({"ticker": t, "side": l.get("side"), "ask": l.get("ask"), "mid": mid,
                        "price_band": None if mid is None else E.price_band(mid),
                        "goalie_start_bucket": tag, **ann})
    priced = [{"ask": p["ask"], "mid": p["mid"]} for p in per_leg if p["ask"] and p["mid"]]
    tv = E.ticket_value(priced, stake_usd) if len(priced) == len(per_leg) and priced else None
    return {"schema": E.SCHEMA_VERSION, "row_type": "prebet_audit", "n_legs": len(ticket_legs),
            "rule_issues": issues, "legs": per_leg, "ticket_value": tv,
            "n_formula_misgrades": sum(1 for p in per_leg if p["cla288"] and any(
                f.startswith("formula_") for f in p["cla288"]["flags"])),
            "shadow_only": True, "shadow_stake_usd": 0.0}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", required=True)
    ap.add_argument("--ticket", required=True, help='JSON: {"stake_usd": 5.0, "protected_picks": true, "legs": [...]}')
    a = ap.parse_args(argv)
    idx = index_rows(json.loads(l) for l in open(a.rows))
    t = json.load(open(a.ticket))
    print(json.dumps(prebet_audit(t["legs"], idx, t["stake_usd"], t.get("protected_picks", True)), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
