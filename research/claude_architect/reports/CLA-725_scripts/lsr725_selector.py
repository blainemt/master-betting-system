#!/usr/bin/env python3
"""CLA-725 leg-selection rules lsr725_v1 (SHADOW PROTOTYPE, UNEXECUTED).

Research/spec only. Never places orders, never sends RFQs, never reads SQLite.
Layers on CLA-717 lsr717_v1 and CLA-679 cla679.rfq_live_gate.v2; only the
CLA-725 additions (R1-R9) plus the minimum gates needed to run a funnel are here.

Run before any use:  python3 lsr725_selector.py --self-check
The numbers in the report came from inline jq (README.md), not from this file.
"""
from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional

EPS = 1e-9
FLOOR = 0.90                 # Blaine's default probability floor
PROT_MIN_ASK = 0.96          # standing *PROT YES evidence rule
ANCHOR_HIDDEN_MAX = 0.025    # R6 (A1)
KAPPA_MAX = 0.25             # CLA-717 V1 (non-anchors)
WIDTH_BLOCK_C = 5            # width >= 5c BLOCK at the re-read (R3)
EMPTY_BID = 0.30
MIN_LEAD_MIN = 10
MAX_LEAD_MIN = 720
H_BUDGET = -math.log(0.70)   # 0.357, CLA-679
GAME_CAP = 2
A_MAX = 4                    # [H] max anchors per ticket
TRUSTED_SOURCES = {"odds_api_commence", "tracker_tip", "espn"}
CORE6 = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}


@dataclass
class Leg:
    ticker: str
    sport: str
    game_key: str
    player: Optional[str]
    leg_type: str
    side: str
    ask: float
    bid: Optional[float]
    start_source: str
    lead_min: Optional[float]
    model_p: Optional[float] = None
    prob_source: Optional[str] = None
    mid_build: Optional[float] = None
    margin_key: Optional[str] = None   # R8: same game + spread market -> one leg
    states: Dict[str, str] = field(default_factory=dict)

    @property
    def mid_now(self) -> Optional[float]:
        if self.bid is None:
            return None
        return (self.ask + self.bid) / 2.0

    @property
    def width_c(self) -> Optional[float]:
        if self.bid is None:
            return None
        return round(100.0 * (self.ask - self.bid), 6)

    @property
    def is_anchor(self) -> bool:
        return self.leg_type.startswith("prot") and self.ask >= PROT_MIN_ASK - EPS


def p_use(leg: Leg) -> Optional[float]:
    """R1/R2: always from mid_now; beta = 0 (no momentum or reversion term)."""
    m = leg.mid_now
    if m is None:
        return None
    if leg.prob_source == "model" and leg.model_p is not None:
        return min(m, leg.model_p)
    return m


def hidden(leg: Leg) -> Optional[float]:
    p = p_use(leg)
    return None if not p else math.log(leg.ask / p)


def kappa(leg: Leg) -> Optional[float]:
    h = hidden(leg)
    return None if h is None else h / (-math.log(leg.ask))


def leg_rules(leg: Leg, venue: str = "kalshi", floor: float = FLOOR) -> str:
    """Return the first failing gate, or PASS. Order matches README P7."""
    if leg.sport not in CORE6:
        return "BLOCK_SPORT"
    if leg.sport == "NCAAB":
        return "G0a_NCAAB"                                   # R9: Kalshi and Dabble default
    if venue == "kalshi" and leg.leg_type.startswith("prot") and leg.ask < PROT_MIN_ASK - EPS:
        return "SWAP_G0c_PROT_LT96"                          # switch player, never tighter rung
    if leg.start_source not in TRUSTED_SOURCES or leg.lead_min is None:
        return "NOT_EVALUATED_CLOCK"                         # R5
    if leg.lead_min > MAX_LEAD_MIN + EPS:
        return "DEFER_OVER_12H"
    if leg.lead_min < MIN_LEAD_MIN + EPS:
        return "BLOCK_INSIDE_10MIN"
    if leg.bid is None or leg.bid < EMPTY_BID - EPS:
        return "NOT_EVALUATED_BID"
    if leg.width_c >= WIDTH_BLOCK_C - EPS:
        return "REQUOTE_WIDTH"                               # R3: re-quote, BLOCK only at re-read
    p = p_use(leg)
    if p < floor - EPS:
        return "SWAP_R1_FLOOR"                               # R1
    if venue == "kalshi" and leg.is_anchor and hidden(leg) > ANCHOR_HIDDEN_MAX + EPS:
        return "SWAP_R6_ANCHOR_HIDDEN"
    if venue == "kalshi" and not leg.is_anchor and kappa(leg) > KAPPA_MAX + EPS:
        return "BLOCK_V1_KAPPA"
    return "PASS"


def bench_factor(lead_build_min: float) -> float:
    """R4: replacement bench multiple."""
    return 1.2 if lead_build_min > 480 + EPS else 1.1


def _caps_ok(ticket: List[Leg], leg: Leg) -> bool:
    games = sum(1 for l in ticket if l.game_key == leg.game_key)
    if games >= GAME_CAP:
        return False
    if leg.player and any(l.player == leg.player for l in ticket):
        return False                                         # V3
    if leg.margin_key and any(l.margin_key == leg.margin_key for l in ticket):
        return False                                         # R8
    return True


def select_rung(cands: List[Leg], target_mult: float, q_expected: float = 1.0) -> dict:
    supply = [l for l in cands if leg_rules(l) == "PASS"]
    anchors = sorted([l for l in supply if l.is_anchor], key=lambda l: hidden(l))
    rest = sorted([l for l in supply if not l.is_anchor], key=lambda l: (kappa(l), -p_use(l)))
    ticket: List[Leg] = []
    H = 0.0
    need = math.log(target_mult / q_expected)
    for l in anchors[:A_MAX] + rest:
        if not _caps_ok(ticket, l):
            continue
        h = hidden(l)
        if H + h > H_BUDGET + EPS:
            continue
        ticket.append(l)
        H += h
        if sum(-math.log(x.ask) for x in ticket) >= need - EPS:
            break
    lnm = sum(-math.log(x.ask) for x in ticket)
    status = "BUILT" if lnm >= need - EPS else "NOT_BUILT_clean_supply"
    return {"rung_target": target_mult, "rung_status": status, "n_legs": len(ticket),
            "supply_mult": round(math.exp(lnm), 3), "H": round(H, 4),
            "shortfall_log": round(max(0.0, need - lnm), 3),
            "pwin_mid": round(math.exp(sum(math.log(p_use(x)) for x in ticket)), 4) if ticket else None,
            "legs": [x.ticker for x in ticket]}


def select_dabble16(cands: List[Leg], floor: float = 0.92) -> dict:
    ok = [l for l in cands if leg_rules(l, venue="dabble", floor=floor) == "PASS"]
    ok.sort(key=lambda l: -p_use(l))
    slip: List[Leg] = []
    for l in ok:
        if len(slip) == 16:
            break
        if _caps_ok(slip, l):
            slip.append(l)
    if len(slip) != 16:
        return {"status": "NO_SLIP_short", "n": len(slip)}
    nhl = any(l.sport == "NHL" for l in slip)
    return {"status": "DRAFT", "n": 16, "finalize_after_pt": "14:30" if nhl else None,
            "pwin_mid": round(math.exp(sum(math.log(p_use(l)) for l in slip)), 4),
            "legs": [l.ticker for l in slip]}


def legs_needed(target_mult: float, avg_ask: float) -> float:
    return math.log(target_mult) / (-math.log(avg_ask))


def _self_check() -> None:
    # Anchor numbers from report section 3.7 (08:26:23 pool).
    barrett = Leg("KXNBAREBPROT-26DEC28NOPTOR-TORRBARRETT9-2", "NBA", "26DEC28NOPTOR", "TORRBARRETT",
                  "prot_yes_floor", "yes", 0.98, 0.95, "odds_api_commence", 493, 0.9806, "model")
    jokic = Leg("KXNBAASTPROT-26DEC28MINDEN-DENNJOKIC15-4", "NBA", "26DEC28MINDEN", "DENNJOKIC",
                "prot_yes_floor", "yes", 0.99, 0.95, "odds_api_commence", 673, 0.9403, "model")
    assert abs(hidden(barrett) - 0.0154) < 5e-4, hidden(barrett)
    assert leg_rules(barrett) == "PASS"
    assert abs(hidden(jokic) - 0.0515) < 5e-4, hidden(jokic)
    assert leg_rules(jokic) == "SWAP_R6_ANCHOR_HIDDEN"
    # Untrusted clock (R5).
    tor = Leg("KXNHLTEAMTOTAL-26DEC29TORANA-X", "NHL", "26DEC29TORANA", None, "team_total_no", "no",
              0.95, 0.94, "kalshi_occurrence_datetime(unreliable)", 2700)
    assert leg_rules(tor) == "NOT_EVALUATED_CLOCK"
    # R1 floor at re-read.
    vgk = Leg("KXNHLTEAMTOTAL-26DEC28VGKMIN-VGK6", "NHL", "26DEC28VGKMIN", None, "team_total_no", "no",
              0.90, 0.88, "odds_api_commence", 163, mid_build=0.93)
    assert leg_rules(vgk) == "SWAP_R1_FLOOR"
    # Width re-quote (R3).
    mcd = Leg("KXNBAREBPROT-26DEC28MINDEN-MINJMCDANIELS3-2", "NBA", "26DEC28MINDEN", "MINJMCDANIELS",
              "prot_yes_floor", "yes", 0.99, 0.94, "odds_api_commence", 673, 0.9837, "model")
    assert leg_rules(mcd) == "REQUOTE_WIDTH"
    # Section 4.4 leg counts.
    assert round(legs_needed(100, 0.95)) == 90
    assert abs(legs_needed(1000, 0.85) - 42.5) < 0.1
    assert abs(H_BUDGET / math.log(100) - 0.0775) < 1e-3
    assert bench_factor(673) == 1.2 and bench_factor(300) == 1.1
    print("self-check OK")


if __name__ == "__main__":
    if "--self-check" in sys.argv:
        _self_check()
    elif len(sys.argv) > 1 and sys.argv[1].endswith(".jsonl"):
        # Shadow funnel over a pool_funnel.jsonl-style file (fields: tk, sp, g, pl, lt, a, b, src, lead, mp, ps)
        out = []
        with open(sys.argv[1]) as fh:
            for line in fh:
                r = json.loads(line)
                leg = Leg(r["tk"], r["sp"], r["g"], r.get("pl"), r["lt"], "yes", r["a"], r.get("b"),
                          r.get("src") or "", r.get("lead"), r.get("mp"), r.get("ps"))
                out.append({"schema": "cla725.leg_select.v1", "mode": "shadow", "promotes": False,
                            "ticker": leg.ticker, "verdict": leg_rules(leg), "p_use": p_use(leg),
                            "hidden": hidden(leg), "kappa": kappa(leg)})
        for o in out:
            print(json.dumps(o))
    else:
        print(__doc__)
