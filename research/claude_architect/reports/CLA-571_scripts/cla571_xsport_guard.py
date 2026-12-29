"""CLA-571 prototype: cross-sport shadow guard for tail-total boosters (research only).

NEVER EXECUTED in the runner (python3 was refused). Shadow-only: it writes rows, it never vetoes,
credits, places, or prices a live leg. Not imported by any production module.

Implements the two measured CLA-571 pieces plus the cited cross-sport rules:
  * OT/extra-period exposure tag for total legs (report section 4).
  * As-of team / starting-pitcher lean against the closing total, display only (section 5).
Leg probability of record stays the two-sided Kalshi mid on a tight quote (CLA-388 K1, CLA-545).
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, asdict
from typing import Iterable, Optional, Sequence

SCHEMA = "cla571.xsport_guard.v1"
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}

# Measured P(OT) by |closing spread| (CLA-571 P1, CLA-085 for NBA/NCAAB, CLA-084 for NHL).
# Keys: (sport, bucket) -> (ot_rate, n). NHL has no closing-spread history on disk.
OT_RATE = {
    ("nfl", "all"): (0.0601, 4591),
    ("nfl", "close"): (0.0628, 1035),   # |spread| <= 2.5
    ("nfl", "mid"): (0.0659, 2519),     # 3 - 7
    ("nfl", "big"): (0.0434, 1037),     # 7.5+
    ("ncaab", "all"): (0.0528, 2233),
    ("ncaab", "close"): (0.0948, 443),  # |spread| <= 3
    ("ncaab", "mid"): (0.0779, 552),    # 3.5 - 7
    ("ncaab", "wide"): (0.0467, 514),   # 7.5 - 14
    ("ncaab", "big"): (0.0124, 724),    # 14.5+
    ("nba", "all"): (0.0436, 344),      # spread does not predict OT (CLA-085: 1 of 86 at <= 3)
    ("ncaaf", "all"): (0.0482, 311),
    ("mlb", "all"): (0.0881, 6347),
    ("mlb", "close"): (0.1007, 2285),   # |home ML prob - 0.5| < 0.05
    ("mlb", "mid"): (0.0828, 3272),     # 0.05 - 0.15
    ("mlb", "big"): (0.0730, 795),      # >= 0.15
    ("nhl", "all"): (0.2216, 4535),
}
# P(+2 sigma over tail | OT) vs | regulation), CLA-571 P1.
OVER2_GIVEN_OT = {"nfl": (0.076, 0.033), "nba": (0.20, 0.018), "ncaab": (0.220, 0.015),
                  "ncaaf": (0.067, 0.027), "mlb": (0.057, 0.043)}


@dataclass
class LegIn:
    leg_id: str            # "<ticker>:<side>"
    sport: str
    series: str            # e.g. KXNHLTOTAL
    side: str              # "yes" | "no"
    line: float            # Over line, e.g. 9.5
    close_total: Optional[float]
    close_spread: Optional[float]   # signed or absolute; abs() is used
    mid: Optional[float]
    width_c: Optional[float]
    quote_ts: str          # ISO time of the quote used; must precede the game start
    game_start_ts: str


@dataclass
class ShadowRow:
    schema: str
    leg_id: str
    sport: str
    p_record: Optional[float]          # = mid on a tight quote; never adjusted here
    ot_tag: str                        # see ot_exposure()
    ot_rate_used: Optional[float]
    ot_tail_share_bound_pp: Optional[float]   # mechanism bound on the leg's miss risk from OT, pp
    lean_points: Optional[float]       # as-of combined lean F (display only)
    lean_tag: str                      # "display_only"
    asof_ok: bool                      # quote_ts < game_start_ts
    acted_on: bool = False             # always False in shadow
    stake_usd: float = 0.0             # always 0.0 in shadow


def spread_bucket(sport: str, abs_spread: Optional[float], ml_close: Optional[float] = None) -> str:
    if sport == "nfl" and abs_spread is not None:
        return "close" if abs_spread <= 2.5 else ("big" if abs_spread > 7 else "mid")
    if sport == "ncaab" and abs_spread is not None:
        if abs_spread <= 3:
            return "close"
        if abs_spread > 14:
            return "big"
        return "mid" if abs_spread <= 7 else "wide"
    if sport == "mlb" and ml_close is not None:
        return "close" if ml_close < 0.05 else ("big" if ml_close >= 0.15 else "mid")
    return "all"


def ot_exposure(sport: str, line: float, abs_spread: Optional[float]) -> tuple[str, Optional[float], Optional[float]]:
    """Return (tag, ot_rate, bound_pp) for an Over-line total leg.

    NHL: an OT/shootout game is tied after regulation (even total) and gains exactly one goal,
    so the final is odd. A NO Over m+0.5 leg can be busted by the OT goal only when m is even
    (regulation tie at m). Lines 9.5 and 11.5 are OT-immune; 8.5 and 10.5 are OT-exposed
    (CLA-084: 142 of 800 Over-8.5 busts and 51 of 219 Over-10.5 busts were OT/SO-caused).
    """
    if sport not in CORE6:
        raise ValueError("out of scope sport")
    if sport == "nhl":
        m = math.floor(line)
        if m % 2 == 1:
            return ("nhl_ot_immune_rung", OT_RATE[("nhl", "all")][0], 0.0)
        return ("nhl_ot_exposed_rung", OT_RATE[("nhl", "all")][0], None)
    b = spread_bucket(sport, abs_spread)
    key = (sport, b) if (sport, b) in OT_RATE else (sport, "all")
    if key not in OT_RATE:
        return ("ot_rate_unknown", None, None)
    rate = OT_RATE[key][0]
    base = OT_RATE[(sport, "all")][0]
    p_ot, p_reg = OVER2_GIVEN_OT.get(sport, (None, None))
    bound = None if p_ot is None else 100.0 * (rate - base) * (p_ot - p_reg)
    tag = f"{sport}_ot_{b}"
    return (tag, rate, None if bound is None else round(bound, 3))


def side_lean(prior_residuals: Sequence[float], k: float = 8.0) -> float:
    """Shrunk as-of lean of one side: sum of earlier-date residuals (final - close total) / (n + k)."""
    return sum(prior_residuals) / (len(prior_residuals) + k)


def game_lean(home_prior: Sequence[float], away_prior: Sequence[float], k: float = 8.0) -> Optional[float]:
    if len(home_prior) < 3 or len(away_prior) < 3:
        return None
    return side_lean(home_prior, k) + side_lean(away_prior, k)


def shadow_rows(legs: Iterable[LegIn], lean_lookup: dict) -> list[dict]:
    out = []
    for lg in legs:
        if lg.sport not in CORE6:
            continue
        tag, rate, bound = ot_exposure(lg.sport, lg.line, None if lg.close_spread is None else abs(lg.close_spread))
        tight = lg.width_c is not None and lg.width_c <= 2
        row = ShadowRow(
            schema=SCHEMA, leg_id=lg.leg_id, sport=lg.sport,
            p_record=lg.mid if tight else None,
            ot_tag=tag, ot_rate_used=rate, ot_tail_share_bound_pp=bound,
            lean_points=lean_lookup.get(lg.leg_id), lean_tag="display_only",
            asof_ok=lg.quote_ts < lg.game_start_ts,
        )
        out.append(asdict(row))
    return out


if __name__ == "__main__":
    demo = [LegIn("KXNHLTOTAL-26DEC03BUFCGY-10:no", "nhl", "KXNHLTOTAL", "no", 9.5, 6.0, None, 0.925, 1,
                  "2026-12-03T23:00:00Z", "2026-12-04T00:00:00Z"),
            LegIn("KXNHLTOTAL-26DEC03BUFCGY-11:no", "nhl", "KXNHLTOTAL", "no", 10.5, 6.0, None, 0.955, 1,
                  "2026-12-03T23:00:00Z", "2026-12-04T00:00:00Z")]
    for r in shadow_rows(demo, {}):
        print(json.dumps(r))
    # Expected: first row ot_tag nhl_ot_immune_rung, second nhl_ot_exposed_rung.
