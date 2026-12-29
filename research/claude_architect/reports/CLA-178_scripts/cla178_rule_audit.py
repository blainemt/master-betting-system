#!/usr/bin/env python3
"""CLA-178 shadow rule audit for Kalshi combo tickets (prototype).

STATUS: NEVER EXECUTED. Python is refused in the research runner that wrote
this file, so nothing below has been run. Run `--selftest` first and expect
`PASS` before trusting any output.

Read-only and offline: takes a ticket as JSON, returns an audit record in the
`combo_rule_audit.v1` layout (report section 9.3). It never places, quotes,
blocks or edits anything. It does not import production code.

Usage:
    python3 cla178_rule_audit.py --selftest
    python3 cla178_rule_audit.py ticket.json            # one ticket or a list
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter
from typing import Any, Dict, List, Optional

SCHEMA = "combo_rule_audit.v1"

# Thresholds (report section 8). Changing any of these is a new version.
BAND_FLOOR = 0.85          # legs asked below this hit 74.5% in the test folds
PAD_HIGH_ASK = 0.975       # 98c+ legs: hit 96.7-97.6% against a 98-99c ask
KAPPA_MAX = 1.25           # ln(mid) / ln(ask); survival cost per unit of payout
PROT_FLOOR_ASK = 0.95      # protected YES floors below this hit 84.6% in sample
SHORT_ZONE_MULT = 25.0     # posted multiple below which fills paid the product
MAX_WIDTH = 0.04           # same as OOS_MAX_SPREAD in the gate (read, not imported)
QUOTE_DRIFT_LOG = 0.02     # allowed rise of ln(quote / product) after one add

# Median share of the posted multiple actually paid, by posted zone.
# Fit period Dec 1-20 (88 percent of the fills); Dec 21-26 in the comment.
PAID_SHARE = [
    (25.0, 0.995),      # 1.016 on Dec 26 (n 6)
    (100.0, 0.725),     # 0.854 (n 16)
    (1000.0, 0.671),    # 0.722 (n 28)
    (float("inf"), 0.474),  # 0.253 (n 30)
]

GAME_LEVEL_TOKENS = ("GAME", "TOTAL", "SPREAD", "WINMARGIN", "1H", "1Q", "1P")
TAIL_TOKENS = ("TOTAL", "SPREAD", "WINMARGIN")


def leg_class(series: str, side: str) -> str:
    """Same class labels as the CLA-175 ticket-leg table."""
    s = series.upper()
    if "PROT" in s:
        return "PROT_YES" if side == "yes" else "PROT_NO"
    if any(t in s for t in TAIL_TOKENS):
        return "TAIL"
    if any(t in s for t in GAME_LEVEL_TOKENS):
        return "ML"
    return "NO_CEIL" if side == "no" else "YES_PROP"


def parse_ticker(market_ticker: str) -> Dict[str, str]:
    parts = market_ticker.split("-")
    series = parts[0]
    game = parts[1] if len(parts) > 1 else ""
    unit = parts[2] if len(parts) >= 4 else "T"
    return {"series": series, "game": game, "unit": unit}


def kappa(ask: float, bid: Optional[float]) -> Optional[float]:
    """ln(mid) / ln(ask). Above 1 means the leg costs more survival than it pays."""
    if bid is None or not (0.0 < ask < 1.0):
        return None
    mid = (ask + bid) / 2.0
    if not (0.0 < mid < 1.0):
        return None
    return math.log(mid) / math.log(ask)


def paid_share(posted_mult: float) -> float:
    for cap, share in PAID_SHARE:
        if posted_mult < cap:
            return share
    return PAID_SHARE[-1][1]


def audit_leg(leg: Dict[str, Any], k_game: int, k_unit: int) -> Dict[str, Any]:
    tk = parse_ticker(leg["market_ticker"])
    side = leg["side"]
    ask = float(leg["ask"])
    bid = leg.get("bid")
    bid = float(bid) if bid is not None else None
    cls = leg_class(tk["series"], side)
    kap = kappa(ask, bid)
    width = (ask - bid) if bid is not None else None
    flags: List[str] = []
    if ask < BAND_FLOOR:
        flags.append("BELOW_BAND")
    if ask >= PAD_HIGH_ASK:
        flags.append("PAD_HIGH")
    if kap is not None and kap > KAPPA_MAX:
        flags.append("KAPPA_HIGH")
    if bid is None:
        flags.append("NO_BID")
    elif width is not None and width > MAX_WIDTH + 1e-9:
        flags.append("WIDE_QUOTE")
    if cls == "YES_PROP":
        flags.append("YES_PROP_NOT_PROT")        # standing rule, hard
    if cls == "PROT_YES" and ask < PROT_FLOOR_ASK:
        flags.append("PROT_FLOOR_SOFT")
    if k_unit >= 2:
        flags.append("SAME_PLAYER")
    return {
        "market_ticker": leg["market_ticker"],
        "side": side,
        "ask": ask,
        "bid": bid,
        "mid": None if bid is None else (ask + bid) / 2.0,
        "cls": cls,
        "game": tk["game"],
        "unit": tk["unit"],
        "k_game": k_game,
        "k_unit": k_unit,
        "independent": k_game == 1,
        "kappa": kap,
        "payout_lift": 1.0 / ask - 1.0,
        "flags": flags,
    }


def audit_ticket(ticket: Dict[str, Any]) -> Dict[str, Any]:
    legs = ticket["legs"]
    parsed = [parse_ticker(l["market_ticker"]) for l in legs]
    game_n = Counter(p["game"] for p in parsed)
    unit_n = Counter((p["game"], p["unit"]) for p in parsed if p["unit"] != "T")
    out_legs = []
    for leg, p in zip(legs, parsed):
        ku = unit_n.get((p["game"], p["unit"]), 1) if p["unit"] != "T" else 1
        out_legs.append(audit_leg(leg, game_n[p["game"]], ku))

    prod_ask = 1.0
    prod_mid = 1.0
    mid_known = True
    for l in out_legs:
        prod_ask *= l["ask"]
        if l["mid"] is None:
            mid_known = False
        else:
            prod_mid *= l["mid"]
    posted = 1.0 / prod_ask if prod_ask > 0 else float("inf")
    share = paid_share(posted)

    flags: List[str] = []
    if not ticket.get("protected_picks", False):
        flags.append("PROTECTED_PICKS_OFF")       # standing rule, hard
    if any("YES_PROP_NOT_PROT" in l["flags"] for l in out_legs):
        flags.append("YES_PROP_NOT_PROT")
    if posted >= SHORT_ZONE_MULT:
        flags.append("LONG_ZONE_DISCOUNT")
    quote = ticket.get("best_quote_price")
    quote_ratio_log = None
    if quote:
        quote_ratio_log = math.log(float(quote) / prod_ask)
        prev = ticket.get("prev_quote_ratio_log")
        if prev is not None and quote_ratio_log - float(prev) > QUOTE_DRIFT_LOG:
            flags.append("ADD_UNDERPAID")
    if ticket.get("reference_maker_present") is False:
        flags.append("BEST_MAKER_ABSENT")

    n = len(out_legs)
    return {
        "schema": SCHEMA,
        "ticket_id": ticket.get("ticket_id"),
        "asof_pt": ticket.get("asof_pt"),
        "mode": "shadow",
        "n_legs": n,
        "n_games": len(game_n),
        "n_same_game_extra": n - len(game_n),
        "share_independent": sum(1 for l in out_legs if l["independent"]) / n if n else None,
        "n_below_band": sum(1 for l in out_legs if "BELOW_BAND" in l["flags"]),
        "n_pad_high": sum(1 for l in out_legs if "PAD_HIGH" in l["flags"]),
        "n_prot_floor_soft": sum(1 for l in out_legs if "PROT_FLOOR_SOFT" in l["flags"]),
        "n_same_player": sum(1 for l in out_legs if "SAME_PLAYER" in l["flags"]),
        "posted_mult": posted,
        "zone": "SHORT" if posted < 25 else "MID" if posted < 100 else "LONG" if posted < 1000 else "XL",
        "expected_paid_share": share,
        "expected_paid_mult": posted * share,
        "p_survive_ask": prod_ask,
        "p_survive_mid": prod_mid if mid_known else None,
        "quote_ratio_log": quote_ratio_log,
        "flags": flags,
        "legs": out_legs,
        # filled by the post-mortem join, never at audit time
        "settled": None,
        "n_miss": None,
        "ticket_hit": None,
    }


def _selftest() -> int:
    t = {
        "ticket_id": "selftest",
        "protected_picks": True,
        "legs": [
            {"market_ticker": "KXNHLTOTAL-26DEC26PITCAR-10", "side": "no", "ask": 0.94, "bid": 0.92},
            {"market_ticker": "KXNBAPTSPROT-26DEC26DETCHI-CHINPOWELL24-10", "side": "yes", "ask": 0.96, "bid": 0.94},
            {"market_ticker": "KXNBAREBPROT-26DEC26DETCHI-DETATHOMPSON9-4", "side": "yes", "ask": 0.91, "bid": 0.88},
            {"market_ticker": "KXNBAAST-26DEC26PHXDAL-DALCFLAGG32-2", "side": "yes", "ask": 0.99, "bid": 0.95},
            {"market_ticker": "KXNBASPREAD-26DEC26NOPBKN-NOP12", "side": "no", "ask": 0.80, "bid": 0.78},
        ],
    }
    a = audit_ticket(t)
    ok = True
    ok &= a["n_legs"] == 5 and a["n_games"] == 4 and a["n_same_game_extra"] == 1
    ok &= abs(a["p_survive_ask"] - 0.94 * 0.96 * 0.91 * 0.99 * 0.80) < 1e-12
    legs = {l["market_ticker"]: l for l in a["legs"]}
    ok &= legs["KXNHLTOTAL-26DEC26PITCAR-10"]["independent"] is True
    ok &= legs["KXNHLTOTAL-26DEC26PITCAR-10"]["cls"] == "TAIL"
    ok &= "PROT_FLOOR_SOFT" in legs["KXNBAREBPROT-26DEC26DETCHI-DETATHOMPSON9-4"]["flags"]
    ok &= "PROT_FLOOR_SOFT" not in legs["KXNBAPTSPROT-26DEC26DETCHI-CHINPOWELL24-10"]["flags"]
    ast = legs["KXNBAAST-26DEC26PHXDAL-DALCFLAGG32-2"]
    ok &= {"PAD_HIGH", "KAPPA_HIGH", "YES_PROP_NOT_PROT"} <= set(ast["flags"])
    ok &= "BELOW_BAND" in legs["KXNBASPREAD-26DEC26NOPBKN-NOP12"]["flags"]
    ok &= "YES_PROP_NOT_PROT" in a["flags"] and a["zone"] == "SHORT"
    # kappa golden value: ln(0.93) / ln(0.94) = 1.1729
    ok &= abs(kappa(0.94, 0.92) - math.log(0.93) / math.log(0.94)) < 1e-12
    ok &= abs(paid_share(300.0) - 0.671) < 1e-12
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        return _selftest()
    if len(argv) < 2:
        print(__doc__)
        return 2
    with open(argv[1], "r", encoding="utf-8") as fh:
        data = json.load(fh)
    tickets = data if isinstance(data, list) else [data]
    for t in tickets:
        print(json.dumps(audit_ticket(t), separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
