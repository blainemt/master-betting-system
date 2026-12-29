"""live_pois_nhl_v1 -- frozen Poisson clock model for NHL live legs (PAPER ONLY).

Spec: research/live_game/PREREG_live_gauss_v1.md, item 2 (NHL Poisson).
Primary-source Kalshi rules check: CONTRACT_RULES_CHECK.md (same dir).
Params: params.json next to this file (sha256 pinned in FREEZE.json). Pure function; no I/O except loading params once.

Model (full-game regular-season NHL only; regulation = 3 x 1200 s = 3600 s; OT = 300 s; shootout = period 5+):
  Remaining regulation goals per team: R_home ~ Poisson(lambda_home * t), R_away ~ Poisson(lambda_away * t), independent.
  lambda_home = lambda_pooled + home_offset, lambda_away = lambda_pooled - home_offset.
  Any game tied after regulation resolves in OT or shootout. Per Kalshi's official regulatory PDFs
  (NHLWINNINGINPERIOD.pdf, NHLSPREADS.pdf, NHLTOTALS.pdf), both OT goals and the shootout winner award
  EXACTLY +1 goal to the winning team:
    final = (f + 1, f) with prob p_home_ot_so, or (f, f + 1) with prob 1 - p_home_ot_so.

Markets (Kalshi-style integer strike N; settles on "x > N - 0.5"):
  ML      line=None, side in {"home", "away"}: P(final_side > final_opp)
  SPREAD  line=N,    side in {"home", "away"}: P(final_side - final_opp > N - 0.5)
  TOTAL   line=N,    side in {"over", "under"}: over = P(final_home + final_away > N - 0.5); under = 1 - over
  Rejects TEAMTOTAL and any other market type (ValueError).

state = {"period": int (1|2|3 reg; 4 OT; 5+ SO), "clock_sec": seconds left in period, "home_score": int, "away_score": int}
Returns raw p in [0, 1] (no clipping inside the model).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

RULE_ID = "live_pois_nhl_v1"
REG_PERIODS = 3
PERIOD_S = 1200.0
REG_TOTAL_S = REG_PERIODS * PERIOD_S

_P = json.loads((Path(__file__).with_name("params.json")).read_text())
LAMBDA_HOME = float(_P["lambda_home"])
LAMBDA_AWAY = float(_P["lambda_away"])
LAMBDA_POOLED = float(_P["lambda_pooled"])
HOME_OFFSET = float(_P["home_offset"])
P_HOME_OT_SO = float(_P["p_home_ot_so"])


def seconds_remaining_reg(period: int, clock_sec: float) -> float:
    """Regulation seconds remaining (0.0 once period >= 4)."""
    p = int(period)
    if p < 1:
        raise ValueError(f"period must be >= 1, got {period!r}")
    c = max(0.0, float(clock_sec))
    if p > REG_PERIODS:
        return 0.0
    c = min(c, PERIOD_S)
    return (REG_PERIODS - p) * PERIOD_S + c


def _poisson_pmf_vec(mu: float) -> list[float]:
    """Exact Poisson(mu) PMF truncated cleanly (tail < 1e-12)."""
    if mu <= 0.0:
        return [1.0]
    k_max = max(25, int(math.ceil(mu + 12.0 * math.sqrt(mu + 1.0))))
    pmf = [0.0] * (k_max + 1)
    pmf[0] = math.exp(-mu)
    for k in range(1, k_max + 1):
        pmf[k] = pmf[k - 1] * mu / k
    s = sum(pmf)
    if s > 0.0 and abs(1.0 - s) > 1e-14:
        pmf = [x / s for x in pmf]
    return pmf


def live_p(state: dict, market_type: str, line: int | float | None = None, side: str = "home") -> float:
    """Return raw model probability in [0, 1] for NHL ML, SPREAD, or TOTAL."""
    mt = str(market_type).upper()
    if mt not in ("ML", "SPREAD", "TOTAL"):
        raise ValueError(f"{RULE_ID} supports ML, SPREAD, TOTAL only; got {market_type!r}")
    sd = str(side).lower()
    if mt in ("ML", "SPREAD") and sd not in ("home", "away"):
        raise ValueError(f"{mt} side must be 'home' or 'away'; got {side!r}")
    if mt == "TOTAL" and sd not in ("over", "under"):
        raise ValueError(f"TOTAL side must be 'over' or 'under'; got {side!r}")

    period = int(state["period"])
    clock_sec = float(state["clock_sec"])
    s_h = int(state["home_score"])
    s_a = int(state["away_score"])
    if s_h < 0 or s_a < 0:
        raise ValueError(f"scores must be non-negative: home={s_h}, away={s_a}")

    threshold = None
    if mt in ("SPREAD", "TOTAL"):
        if line is None:
            raise ValueError(f"{mt} requires integer strike line N")
        threshold = float(line) - 0.5

    # In OT (period 4) or SO (period 5+): if already non-tied, game-winning goal has been recorded.
    if period > REG_PERIODS:
        if s_h != s_a:
            outcomes = ((s_h, s_a, 1.0),)
        else:
            outcomes = (
                (s_h + 1, s_a, P_HOME_OT_SO),
                (s_h, s_a + 1, 1.0 - P_HOME_OT_SO),
            )
        prob = 0.0
        for fh, fa, w in outcomes:
            if mt == "ML":
                hit = (fh > fa) if sd == "home" else (fa > fh)
            elif mt == "SPREAD":
                margin = (fh - fa) if sd == "home" else (fa - fh)
                hit = margin > threshold  # type: ignore[operator]
            else:  # TOTAL
                hit = (fh + fa) > threshold  # type: ignore[operator]
            if hit:
                prob += w
        if mt == "TOTAL" and sd == "under":
            prob = 1.0 - prob
        return min(1.0, max(0.0, prob))

    t = seconds_remaining_reg(period, clock_sec)
    ph = _poisson_pmf_vec(LAMBDA_HOME * t)
    pa = _poisson_pmf_vec(LAMBDA_AWAY * t)

    prob = 0.0
    if mt == "TOTAL":
        for rh, wh in enumerate(ph):
            if wh < 1e-15:
                continue
            fh = s_h + rh
            for ra, wa in enumerate(pa):
                if wa < 1e-15:
                    continue
                fa = s_a + ra
                tot = fh + fa + (1 if fh == fa else 0)
                if tot > threshold:  # type: ignore[operator]
                    prob += wh * wa
        if sd == "under":
            prob = 1.0 - prob
    elif mt == "ML":
        for rh, wh in enumerate(ph):
            if wh < 1e-15:
                continue
            fh = s_h + rh
            for ra, wa in enumerate(pa):
                if wa < 1e-15:
                    continue
                fa = s_a + ra
                w = wh * wa
                if fh > fa:
                    if sd == "home":
                        prob += w
                elif fa > fh:
                    if sd == "away":
                        prob += w
                else:
                    prob += w * (P_HOME_OT_SO if sd == "home" else (1.0 - P_HOME_OT_SO))
    else:  # SPREAD
        for rh, wh in enumerate(ph):
            if wh < 1e-15:
                continue
            fh = s_h + rh
            for ra, wa in enumerate(pa):
                if wa < 1e-15:
                    continue
                fa = s_a + ra
                w = wh * wa
                if fh != fa:
                    margin = (fh - fa) if sd == "home" else (fa - fh)
                    if margin > threshold:  # type: ignore[operator]
                        prob += w
                else:
                    # Tied after regulation: +1 for home w.p. P_HOME_OT_SO, -1 w.p. 1-P_HOME_OT_SO
                    if 1.0 > threshold:  # type: ignore[operator]
                        prob += w * (P_HOME_OT_SO if sd == "home" else (1.0 - P_HOME_OT_SO))
                    if -1.0 > threshold:  # type: ignore[operator]
                        prob += w * ((1.0 - P_HOME_OT_SO) if sd == "home" else P_HOME_OT_SO)

    return min(1.0, max(0.0, prob))
