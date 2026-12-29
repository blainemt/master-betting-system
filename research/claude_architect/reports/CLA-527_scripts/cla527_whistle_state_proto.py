"""CLA-527 whistle-state shadow tagger (prototype, LOG ONLY).

NOT EXECUTED: python3 was refused in the parallel runner on 2026-12-28. The jq
programs in README.md are the reference implementation for the numbers in the
report. This file encodes the feature definitions, constants, caps and lints of
report sections 8-9 so a later session can run its self-test and wire it into a
shadow logger. It never selects, vetoes, re-rungs, stakes or changes Dabble legs.

Standing rules enforced here:
- core six sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB);
- YES player props must be *PROT (lint only, never altered);
- NCAAB rows are flagged ncaab_excluded=True (live-ticket exclusion);
- action is always LOG_ONLY.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
PLAYER_FAMILIES = ("PLAYER_FLOOR", "PLAYER_CEILING")
PREBET_CAP_PP = 1.0
LIVE_CAP_PP = 2.0
Z_CLIP = 2.5


@dataclass(frozen=True)
class SportConst:
    r_crew: float                  # sqrt of crew R^2 on game whistle (report section 5)
    oracle: dict                   # hit-prob points per SD of realised whistle (CLA-519), by family, NO side
    live_b: float                  # H2 points per SD of h1_whistle_z (report section 6); 0 = null
    h2_sigma: float                # H2 residual SD (points)
    split_half_valid: bool         # controlled H2-on-H1 slope >= 0
    crew_pregame: bool             # crew published before tip


CONST = {
    "NBA": SportConst(0.134, {"NO_OVER_TAIL": -4.3, "YES_OVER_FLOOR": 4.2}, 0.0, 12.7, False, True),
    "NHL": SportConst(0.106, {"NO_OVER_TAIL": -2.3, "YES_OVER_FLOOR": 2.5}, 0.0, float("nan"), True, True),
    "NCAAB": SportConst(0.32, {"NO_OVER_TAIL": -5.8, "YES_OVER_FLOOR": 4.7}, 0.82, 11.0, True, False),
    "NFL": SportConst(0.0, {}, 0.0, 9.3, True, False),
    "NCAAF": SportConst(0.0, {"NO_OVER_TAIL": -1.5}, 0.0, 10.2, True, False),
    "MLB": SportConst(0.0, {}, 0.0, float("nan"), True, True),
}


def _clip(x: float, c: float) -> float:
    return max(-c, min(c, x))


def norm_pdf(z: float) -> float:
    return math.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi)


def norm_ppf(p: float) -> float:
    """Inverse normal CDF by bisection (no scipy dependency)."""
    if not 0.0 < p < 1.0:
        raise ValueError("p must be in (0, 1)")
    lo, hi = -10.0, 10.0
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if 0.5 * (1.0 + math.erf(mid / math.sqrt(2.0))) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def split_half_reliability(r: float, nhl_one_vs_two: bool = False) -> float:
    """Full-game reliability from a split-half correlation (report section 4)."""
    if nhl_one_vs_two:
        rho1 = (r * r + math.sqrt(r ** 4 + 8.0 * r * r)) / 4.0
        return 3.0 * rho1 / (1.0 + 2.0 * rho1)
    return 2.0 * r / (1.0 + r)


def nhl_team_expected_ppo(h_taken: float, h_drawn: float, h_n: int,
                          a_taken: float, a_drawn: float, a_n: int,
                          league: float = 3.2, k: float = 10.0) -> Optional[float]:
    """As-of team-style expected game PP opportunities (sums over earlier games)."""
    if min(h_n, a_n) < 10:
        return None
    s = lambda tot, n: (tot + k * league) / (n + k)
    return (s(h_taken, h_n) + s(a_drawn, a_n)) / 2.0 + (s(a_taken, a_n) + s(h_drawn, h_n)) / 2.0


@dataclass
class Game:
    sport: str
    game_key: str
    decision_ts: str
    crew_status: str = "MISSING"          # PUBLISHED_PREGAME|POSTGAME_PROXY|MISSING|NOT_COVERED
    crew_z: Optional[float] = None
    team_xw_z: Optional[float] = None
    h1_whistle_z: Optional[float] = None  # halftime only; never pre-bet


@dataclass
class Leg:
    sport: str
    ticker: str
    side: str
    family: str
    game_key: str
    mid: float
    phase: str = "PREGAME"
    is_yes_player_prop: bool = False
    is_prot: bool = False
    extra: dict = field(default_factory=dict)


def bucket(z: Optional[float]) -> str:
    if z is None:
        return "NONE"
    return "HIGH" if z >= 1.0 else ("LOW" if z <= -1.0 else "MID")


def implied_shift_pp(g: Game, leg: Leg) -> float:
    c = CONST[leg.sport]
    if leg.family in PLAYER_FAMILIES or g.crew_z is None:
        return 0.0
    if g.crew_status != "PUBLISHED_PREGAME":
        return 0.0                     # post-game proxies are research backfill only
    o = c.oracle.get(leg.family, 0.0)
    sign = 1.0 if leg.side == "no" or leg.family == "YES_OVER_FLOOR" else -1.0
    return _clip(c.r_crew * o * _clip(g.crew_z, Z_CLIP) * sign, PREBET_CAP_PP)


def live_shift_pp(g: Game, leg: Leg) -> Optional[float]:
    c = CONST[leg.sport]
    if leg.phase != "LIVE" or g.h1_whistle_z is None or c.live_b == 0.0:
        return None
    if leg.family not in ("NO_OVER_TAIL", "YES_OVER_FLOOR"):
        return None
    zq = norm_ppf(min(max(leg.mid, 1e-4), 1 - 1e-4))
    delta = 100.0 * norm_pdf(zq) * c.live_b * _clip(g.h1_whistle_z, Z_CLIP) / c.h2_sigma
    # more H1 whistle -> more H2 points: hurts NO Over, helps YES Over
    delta = -delta if leg.family == "NO_OVER_TAIL" else delta
    return _clip(delta, LIVE_CAP_PP)


def tag_leg(g: Game, leg: Leg) -> dict:
    if leg.sport not in SPORTS:
        raise ValueError(f"sport {leg.sport} outside core six")
    if g.sport != leg.sport or g.game_key != leg.game_key:
        raise ValueError("leg/game mismatch")
    s_pre = implied_shift_pp(g, leg)
    s_live = live_shift_pp(g, leg)
    shift = s_live if s_live is not None else s_pre
    return {
        "schema": "cla527.whistle_state.leg.v1",
        "sport": leg.sport, "ticker": leg.ticker, "side": leg.side, "family": leg.family,
        "game_key": leg.game_key, "phase": leg.phase, "mid": leg.mid,
        "crew_bucket": bucket(g.crew_z),
        "implied_shift_pp": round(s_pre, 4),
        "live_shift_pp": None if s_live is None else round(s_live, 4),
        "p_shadow": round(min(0.9999, max(0.0001, leg.mid + shift / 100.0)), 4),
        "action": "LOG_ONLY",
        "prot_lint": "PROT_REQUIRED" if (leg.is_yes_player_prop and not leg.is_prot) else "OK",
        "ncaab_excluded": leg.sport == "NCAAB",
        "outcome": None, "miss_tag": None,
    }


def miss_tag(row: dict, hit: bool, realised_harmful: bool, h1_z: Optional[float]) -> Optional[str]:
    """Post-mortem tag after grading (realised information only)."""
    if hit:
        return None
    if (row["sport"] in ("NCAAB", "NBA") and row["family"] in ("NO_OVER_TAIL", "YES_OVER_FLOOR")
            and h1_z is not None):
        harmful = h1_z >= 1.0 if row["family"] == "NO_OVER_TAIL" else h1_z <= -1.0
        if harmful:
            return "INGAME_WHISTLE_MISS"
    return "WHISTLE_CONSISTENT_MISS" if realised_harmful else None


def _self_test() -> None:
    # split-half constants reproduce report section 4
    assert abs(split_half_reliability(0.25) - 0.4) < 1e-9
    # report r12 0.120 is rounded; 0.12 exactly gives 0.2272
    assert abs(split_half_reliability(0.12, nhl_one_vs_two=True) - 0.225) < 0.005
    # NBA NO Over leg, HIGH pregame crew z 1.8 -> 0.134*4.3*1.8 = 1.04 -> capped at -1.0
    g = Game("NBA", "26DEC30BOSNYK", "2026-12-30T17:00:00Z", "PUBLISHED_PREGAME", 1.8)
    r = tag_leg(g, Leg("NBA", "KXNBATOTAL-X", "no", "NO_OVER_TAIL", g.game_key, 0.90))
    assert r["implied_shift_pp"] == -1.0 and r["p_shadow"] == 0.89 and r["action"] == "LOG_ONLY"
    # post-game proxy crew never shifts
    g2 = Game("NBA", g.game_key, g.decision_ts, "POSTGAME_PROXY", 1.8)
    assert tag_leg(g2, Leg("NBA", "T", "no", "NO_OVER_TAIL", g.game_key, 0.9))["implied_shift_pp"] == 0.0
    # player props never shift; unprotected YES prop is linted
    r = tag_leg(g, Leg("NBA", "KXNBAPTS-X", "yes", "PLAYER_FLOOR", g.game_key, 0.93, is_yes_player_prop=True))
    assert r["implied_shift_pp"] == 0.0 and r["prot_lint"] == "PROT_REQUIRED"
    # NCAAB live: 100*phi(1.2816)*0.82*1.5/11 = 1.96 -> NO Over shift -1.96
    gn = Game("NCAAB", "G1", "2026-12-30T02:00:00Z", "NOT_COVERED", None, None, 1.5)
    r = tag_leg(gn, Leg("NCAAB", "KXNCAAMBTOTAL-X", "no", "NO_OVER_TAIL", "G1", 0.90, phase="LIVE"))
    assert -2.0 <= r["live_shift_pp"] < -1.9 and r["ncaab_excluded"] is True
    # NBA live slope is null -> no live shift
    gl = Game("NBA", "G2", "x", "PUBLISHED_PREGAME", 0.0, None, 2.0)
    assert tag_leg(gl, Leg("NBA", "T", "no", "NO_OVER_TAIL", "G2", 0.9, phase="LIVE"))["live_shift_pp"] is None
    # out-of-scope sport rejected
    try:
        tag_leg(Game("NBA", "G", "x"), Leg("SOCCER", "T", "no", "NO_OVER_TAIL", "G", 0.9))
        raise AssertionError("expected rejection")
    except ValueError:
        pass
    # NHL team expected PP: equal teams at league rate -> 6.4
    assert abs(nhl_team_expected_ppo(32, 32, 10, 32, 32, 10) - 6.4) < 1e-9
    assert nhl_team_expected_ppo(32, 32, 9, 32, 32, 10) is None
    print("cla527 self-test ok")


if __name__ == "__main__":
    _self_test()
