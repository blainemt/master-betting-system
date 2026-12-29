"""CLA-781 shadow layer: select and price legs on the Kalshi mid, keep the G715 width
block as an execution guard, and demote the stale-quote hold to a re-quote action.

Research / shadow only. UNEXECUTED (python3 needs approval in the Claude Architect
runner). Never imported by production code. It changes no verdict used by the placer.

Schema: cla781.mid_select_shadow.v1 (one row per candidate leg at the submit re-quote).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict
from typing import Iterable, Optional

CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
WIDE_C = 5            # G715 EXCLUDE_WIDE_QUOTE; walk-forward kept 5c (F1)
STALE_MIN = 90        # G715 REQUOTE_STALE_QUOTE; CLA-781: re-quote, never drop on age alone
PROT_YES_FLOOR = 0.96 # standing rule; CLA-781 P1: 95c went 23/26, 96c+ 85/85
MID_FLOORS = (0.90, 0.95)


@dataclass
class Quote:
    leg: str
    sport: str
    market: str
    side: str
    is_prop: bool
    is_prot: bool
    ask: Optional[float]
    bid: Optional[float]
    quote_age_min: Optional[float]
    in_play: bool
    inj_first: Optional[str] = None
    inj_now: Optional[str] = None


@dataclass
class ShadowRow:
    schema: str
    leg: str
    sport: str
    leg_class: str
    ask: Optional[float]
    bid: Optional[float]
    mid: Optional[float]
    width_c: Optional[int]
    p_leg: Optional[float]
    mid_band: str
    g715_like: str          # PASS / HOLD / BLOCK as G715 would print (tracker-evaluable rules)
    cla781_action: str      # KEEP / REQUOTE / DROP
    reasons: list
    selection_effect: str = "none_shadow_only"


def leg_class(q: Quote) -> str:
    if q.is_prop:
        return "yes_floor" if q.side == "yes" else "no_ceiling"
    if q.market in ("total", "totals"):
        return "total_" + q.side
    if q.market in ("spread", "spreads"):
        return "spread_" + q.side
    return "ml"


def evaluate(q: Quote) -> ShadowRow:
    mid = None
    width = None
    if q.ask is not None and q.bid is not None and q.bid > 0:
        mid = (q.ask + q.bid) / 2.0
        width = round((q.ask - q.bid) * 100)
    reasons = []
    drop = False
    requote = False
    if q.sport not in CORE:
        reasons.append("BLOCK_NON_CORE_SPORT"); drop = True
    if q.sport == "ncaab":
        reasons.append("BLOCK_LIVE_EXCLUDED_SPORT"); drop = True
    if q.is_prop and q.side == "yes" and not q.is_prot:
        reasons.append("BLOCK_YES_PROP_WITHOUT_PROT"); drop = True
    if q.is_prot and q.side == "yes" and q.ask is not None and q.ask < PROT_YES_FLOOR:
        reasons.append("BLOCK_PROT_YES_UNDER_96C"); drop = True
    if q.in_play:
        reasons.append("BLOCK_IN_PLAY_ON_PREGAME_TICKET"); drop = True
    if width is not None and width > WIDE_C:
        reasons.append("EXCLUDE_WIDE_QUOTE"); drop = True
    if mid is None:
        reasons.append("HOLD_NO_QUOTE"); requote = True
    if q.quote_age_min is None or q.quote_age_min > STALE_MIN:
        reasons.append("REQUOTE_STALE_QUOTE"); requote = True
    if q.inj_first is not None and q.inj_now is not None and q.inj_first != q.inj_now:
        reasons.append("HOLD_NEWS_CHANGED"); requote = True
    if q.is_prop and q.inj_now is None:
        reasons.append("HOLD_INJURY_NOT_EVALUATED"); requote = True

    g715 = "BLOCK" if drop else ("HOLD" if requote else "PASS")
    action = "DROP" if drop else ("REQUOTE" if requote else "KEEP")
    band = "none"
    if mid is not None:
        band = ">=0.95" if mid >= 0.95 else (">=0.90" if mid >= 0.90 else "<0.90")
    return ShadowRow("cla781.mid_select_shadow.v1", q.leg, q.sport, leg_class(q), q.ask,
                     q.bid, mid, width, mid, band, g715, action, reasons)


def score_forward(rows: Iterable[dict]) -> dict:
    """rows: shadow rows joined to settlement with integer field y and string date d.
    Returns per-date paired lift of mid>=0.90 selection vs ask>=0.90 selection and the
    date-clustered t used in the promotion criteria (section 7 of the report)."""
    by_d: dict = {}
    for r in rows:
        by_d.setdefault(r["d"], []).append(r)
    diffs = []
    for d, rs in sorted(by_d.items()):
        a = [r["y"] for r in rs if r["ask"] is not None and r["ask"] >= 0.90]
        b = [r["y"] for r in rs if r["mid"] is not None and r["mid"] >= 0.90 and r["cla781_action"] != "DROP"]
        if len(a) >= 20 and len(b) >= 20:
            diffs.append(sum(b) / len(b) - sum(a) / len(a))
    if len(diffs) < 2:
        return {"dates": len(diffs), "mean_pp": None, "t": None}
    mu = sum(diffs) / len(diffs)
    var = sum((x - mu) ** 2 for x in diffs) / (len(diffs) - 1)
    t = mu / math.sqrt(var / len(diffs)) if var > 0 else None
    return {"dates": len(diffs), "mean_pp": 100 * mu, "t": t}


if __name__ == "__main__":
    import unittest

    class T(unittest.TestCase):
        def test_wide_drops_and_p_leg_is_mid(self):
            r = evaluate(Quote("X:no", "nba", "player_points", "no", True, False, 0.96, 0.80, 10, False, "A", "A"))
            self.assertEqual(r.cla781_action, "DROP")
            self.assertAlmostEqual(r.p_leg, 0.88)

        def test_stale_requotes_not_drops(self):
            r = evaluate(Quote("X:no", "nba", "player_points", "no", True, False, 0.93, 0.92, 140, False, "A", "A"))
            self.assertEqual(r.cla781_action, "REQUOTE")

        def test_prot_95_blocks(self):
            r = evaluate(Quote("XPROT:yes", "nba", "player_points", "yes", True, True, 0.95, 0.94, 5, False, "A", "A"))
            self.assertIn("BLOCK_PROT_YES_UNDER_96C", r.reasons)

        def test_prot_96_keeps(self):
            r = evaluate(Quote("XPROT:yes", "nba", "player_points", "yes", True, True, 0.96, 0.95, 5, False, "A", "A"))
            self.assertEqual(r.cla781_action, "KEEP")
            self.assertEqual(r.mid_band, ">=0.95")

    unittest.main()
