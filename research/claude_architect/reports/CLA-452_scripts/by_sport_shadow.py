#!/usr/bin/env python3
"""CLA-452 by-sport pre-bet shadow writer (prototype, NOT executed, NOT wired to production).

Research-only. Reads a candidate ticket (list of legs) plus the slate's earlier tickets and
writes one shadow row per leg and one per ticket (schemas cla452.sport_leg_shadow.v1 and
cla452.sport_ticket_shadow.v1, see the CLA-452 report section 9). It never places, edits or
blocks anything. Leg fields expected: ticker, side, ask, mid (optional), sport.

Python could not be run in the CLA-452 runner; every number in the report comes from the
inline jq programs in README.md. Test this file before any use.
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter
from typing import Any, Iterable, Mapping

CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED_SPORTS = {"ncaab"}          # standing order: no NCAAB legs on live tickets
PROT_YES_MIN_ASK = 0.96                   # F1: *PROT YES under 96c destroys value
TAIL_TOTAL_NO_MIN_ASK = 0.85              # F3 shadow lead (not promoted)
REUSE_CAP_YES, REUSE_CAP_NO = 2, 1        # existing production caps, kept as checks
GAME_LINE_TOKENS = ("GAME", "SPREAD", "TOTAL", "WINMARGIN", "1H", "1Q")
SCHEMA_LEG = "cla452.sport_leg_shadow.v1"
SCHEMA_TICKET = "cla452.sport_ticket_shadow.v1"


def series(ticker: str) -> str:
    return ticker.split("-")[0].upper()


def leg_class(leg: Mapping[str, Any]) -> str:
    s, side = series(leg["ticker"]), str(leg.get("side", "yes")).lower()
    if "PROT" in s:
        return "prot_floor_yes" if side == "yes" else "prot_no"
    if any(tok in s for tok in GAME_LINE_TOKENS):
        return "game_line"
    return "prop_no_ceiling" if side == "no" else "std_prop_yes"


def leg_key(leg: Mapping[str, Any]) -> str:
    return f"{leg['ticker'].replace('PROT', '')}:{str(leg.get('side', 'yes')).lower()}"


def leg_row(leg: Mapping[str, Any], prior_uses: Counter) -> dict:
    sport = str(leg.get("sport", "")).lower()
    side = str(leg.get("side", "yes")).lower()
    ask = float(leg["ask"])
    mid = leg.get("mid")
    p = float(mid) if mid is not None else ask   # mid is the leg probability (CLA-274/281)
    cls = leg_class(leg)
    s = series(leg["ticker"])
    uses = prior_uses[leg_key(leg)] + 1
    flags = {
        "non_core_sport": sport not in CORE_SPORTS,
        "live_excluded_sport": sport in LIVE_EXCLUDED_SPORTS,
        "prot_yes_sub96": cls == "prot_floor_yes" and ask < PROT_YES_MIN_ASK,
        "yes_prop_not_prot": cls == "std_prop_yes",
        "reuse_over_cap": uses > (REUSE_CAP_YES if side == "yes" else REUSE_CAP_NO),
        "tail_total_no85": cls == "game_line" and side == "no" and "TOTAL" in s
                            and ask >= TAIL_TOTAL_NO_MIN_ASK and sport != "ncaab",
        "spread_no85": cls == "game_line" and side == "no" and ("SPREAD" in s or "WINMARGIN" in s)
                       and ask >= 0.85,
    }
    if flags["non_core_sport"] or flags["live_excluded_sport"]:
        action = "drop"
    elif flags["prot_yes_sub96"] or flags["yes_prop_not_prot"] or flags["reuse_over_cap"]:
        action = "switch"   # different player / game, never a tighter rung of the same player
    else:
        action = "keep"
    return {
        "schema": SCHEMA_LEG, "ticker": leg["ticker"], "side": side, "sport": sport,
        "cls": cls, "series": s, "ask": ask, "mid": mid, "p_leg": p,
        "half_spread_cost": (math.log(ask / float(mid)) if mid else None),
        "uses_on_slate_incl_this": uses, "flags": flags, "shadow_action": action,
    }


def ticket_rows(legs: list, prior_tickets: Iterable[list], posted_multiple: float | None,
                stake_usd: float, ticket_id: str) -> tuple[list, dict]:
    prior = Counter(leg_key(l) for t in prior_tickets for l in t)
    rows = [leg_row(l, prior) for l in legs]
    kept = [r for r in rows if r["shadow_action"] == "keep"]
    p_clean = math.prod(r["p_leg"] for r in rows)
    p_clean_kept = math.prod(r["p_leg"] for r in kept) if kept else 0.0
    exp_miss = sum(1 - r["p_leg"] for r in rows)
    ticket = {
        "schema": SCHEMA_TICKET, "ticket": ticket_id, "stake_usd": round(stake_usd, 2),
        "n_legs": len(rows), "legs_by_sport": dict(Counter(r["sport"] for r in rows)),
        "n_prot_yes_sub96": sum(r["flags"]["prot_yes_sub96"] for r in rows),
        "n_reuse_over_cap": sum(r["flags"]["reuse_over_cap"] for r in rows),
        "n_tail_total_no85": sum(r["flags"]["tail_total_no85"] for r in rows),
        "exp_miss_mid": round(exp_miss, 3), "p_clean_mid": p_clean,
        "posted_multiple": posted_multiple,
        "usd_back_per_usd_if_all_hit_mid": (posted_multiple * p_clean) if posted_multiple else None,
        "cf_after_rules": {"n_legs": len(kept), "p_clean_mid": p_clean_kept,
                           "fair_multiple": (1 / p_clean_kept) if p_clean_kept else None},
        "verdict_shadow": "WARN" if any(r["shadow_action"] != "keep" for r in rows) else "PASS",
    }
    return rows, ticket


if __name__ == "__main__":
    # usage: by_sport_shadow.py candidate.json [prior_tickets.json]  (writes JSONL to stdout)
    cand = json.load(open(sys.argv[1]))
    prior = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else []
    legs = cand["legs"] if isinstance(cand, dict) else cand
    rows, t = ticket_rows(legs, prior, cand.get("posted_multiple") if isinstance(cand, dict) else None,
                          float(cand.get("stake_usd", 0)) if isinstance(cand, dict) else 0.0,
                          cand.get("ticket", "candidate") if isinstance(cand, dict) else "candidate")
    for r in rows + [t]:
        print(json.dumps(r))
