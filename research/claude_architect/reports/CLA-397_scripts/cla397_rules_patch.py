"""CLA-397 rule changes on top of CLA-371's cla371_rules.py (SHADOW ONLY, UNEXECUTED).

python3 was refused in the worker that wrote this file. It has NOT been run.
The test vectors at the bottom are copied from inline jq runs (see README.md).
The file places no order, sends no RFQ, opens no database and imports no trading client.

Changes against CLA-371 (report section 3):
  C1  Rung gate: compare ln(posted) with ln(need_posted); never qp(u) against a posted target.
  C2  CELL_HISTORY_VETO retired; NEW_CELL becomes a display-only flag (history n < 100).
  C3  Booster priority: game/team TOTAL NO first; spread NO gets no priority; NHL spread NO is flagged.
  C4  Dabble: leg probability = q; MODEL_OVER_MARKET (pe - q > 0.01) is a display flag, not a veto.
  C5  Dabble: NCAAB excluded by default, matching the live-ticket standing order (Blaine may override).
  C6  build_rung actually uses ANCHOR_RESERVE when no ANCHOR is left (spec/code mismatch in CLA-371).
"""
from __future__ import annotations

import math

# ---- C1: rung target ------------------------------------------------------
DOLLAR_FLOOR_F = 0.001525          # CLA-361 walk-forward floor entering Dec 27


def need_posted(target: float, f: float = DOLLAR_FLOOR_F) -> float | None:
    """Posted multiple needed to be paid `target` (CLA-361 R1). None above the cap."""
    inv = 1.0 / target - f
    return None if inv <= 0 else 1.0 / inv


def rung_reached(u_posted_log: float, target: float) -> bool:
    """C1. u_posted_log = sum ln(1/ask). One posted-to-fill model only (CLA-361)."""
    need = need_posted(target)
    return need is not None and u_posted_log >= math.log(need)


def legs_needed(target: float, ask: float) -> float | None:
    need = need_posted(target)
    return None if need is None else math.log(need) / math.log(1.0 / ask)


# ---- C3: booster priority -------------------------------------------------
BOOSTER_PRIORITY = {          # lower = earlier; ties broken by kappa, then mid
    "tail_total_no": 0,       # game total NO: placed +5.6 pp (n 89 incl. team totals), LODO >= +4.3
    "team_total_no": 0,
    "spread_no": 1,           # placed +2.6 pp (SE 4.2); NBA +5.9, NHL -2.1
    "team_total_yes": 1,
    "moneyline_yes": 2,
}


def booster_sort_key(leg) -> tuple:
    return (BOOSTER_PRIORITY.get(leg.leg_type, 3), -leg.kappa, -leg.mid)


def booster_flags(leg, hist_n: int | None) -> list[str]:
    out = []
    if hist_n is not None and hist_n < 100:
        out.append("NEW_CELL")                     # C2: display only
    if leg.sport == "nhl" and leg.leg_type == "spread_no":
        out.append("NHL_SPREAD_NO_WEAK")           # C3: display only
    return out


# ---- C4/C5: Dabble ---------------------------------------------------------
DABBLE_EXCLUDE_DEFAULT = {"cbb", "ncaab"}          # C5


def dabble_leg_prob(q: float, pe: float | None) -> float:
    """C4: the market no-vig q is the leg probability. pe never raises it."""
    return q


def dabble_flags(q: float, pe: float | None) -> list[str]:
    return ["MODEL_OVER_MARKET"] if pe is not None and pe - q > 0.01 else []


# ---- test vectors (from jq) --------------------------------------------------
def _tests():
    assert round(need_posted(100)) == 118
    assert round(need_posted(250)) == 404
    assert round(need_posted(500)) == 2105
    assert need_posted(1000) is None
    assert [round(legs_needed(100, a), 1) for a in (0.85, 0.90, 0.94)] == [29.4, 45.3, 77.1]
    assert [round(legs_needed(250, a), 1) for a in (0.85, 0.90, 0.94)] == [36.9, 57.0, 97.0]
    assert [round(legs_needed(500, a), 1) for a in (0.85, 0.90, 0.94)] == [47.1, 72.6, 123.7]
    # Dec 28 20:56 strict build: u = 0.6344 -> 1.9x posted, far short of 118x
    assert not rung_reached(0.6343924235739841, 100)
    assert dabble_flags(0.65, 0.69) == ["MODEL_OVER_MARKET"]
    assert dabble_flags(0.65, 0.655) == []
    assert dabble_leg_prob(0.65, 0.69) == 0.65


if __name__ == "__main__":
    _tests()
    print("ok")
