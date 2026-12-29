"""live_gauss_nba_tt_v1 -- frozen Gaussian clock model for NBA live TEAMTOTAL legs (PAPER ONLY).

Spec: research/live_game/PREREG_live_gauss_v1.md, section "Specification", item 1 (Gaussian family), NBA TEAMTOTAL only.
Params: params.json next to this file (sha256 pinned in FREEZE.json). Pure function; no I/O except loading params once.
Does NOT touch clock_emp_v1.

Model. Seconds remaining t in the CURRENT segment (regulation = 4 x 720 s = 2880 s; each OT = 300 s).
Remaining points to the end of the segment for team i: R_i ~ Normal(r_i * t, a * t), r_home = r + h, r_away = r - h,
corr(R_home, R_away) = rho (residual correlation fit on training snapshots).
  remaining margin (home-away) ~ N(2 h t, 2 a t (1 - rho)); remaining total ~ N(2 r t, 2 a t (1 + rho));
  with equal team variances these two are uncorrelated, hence (jointly Gaussian) independent.
End-of-segment tie := end margin D in (-0.5, 0.5). A tie goes to OT from the same family with t = 300 s.
Repeated OTs are geometric (truncated at MAX_OT extra OTs).
Market (line N, Kalshi-style integer strike; "team final > N - 0.5"):
  TEAMTOTAL P(final points of `side` > N - 0.5)
state = {"period": int (1..4 = quarters; 5+ = OT), "clock_sec": seconds left in period, "home_score": int, "away_score": int}
side  = "home" | "away".  Returns raw p in [0, 1] (no clipping).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

RULE_ID = "live_gauss_nba_tt_v1"
REG_PERIODS, QUARTER_S, OT_S = 4, 720.0, 300.0
MAX_OT = 4
_P = json.loads((Path(__file__).with_name("params.json")).read_text())
R, H, A, RHO = float(_P["r"]), float(_P["home_offset"]), float(_P["a"]), float(_P["rho"])


def _phi(x: float) -> float:
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def _gt(c: float, mu: float, var: float) -> float:
    """P(X > c), X ~ N(mu, var); var == 0 -> point mass."""
    if var <= 0:
        return 1.0 if mu > c else 0.0
    return 1.0 - _phi((c - mu) / math.sqrt(var))


def _band(mu: float, var: float) -> float:
    """P(-0.5 < X < 0.5)."""
    if var <= 0:
        return 1.0 if -0.5 < mu < 0.5 else 0.0
    s = math.sqrt(var)
    return _phi((0.5 - mu) / s) - _phi((-0.5 - mu) / s)


def seconds_remaining(period: int, clock_sec: float) -> float:
    """Seconds left in the current segment (regulation or the current OT)."""
    period, clock_sec = int(period), max(0.0, float(clock_sec))
    if 1 <= period <= REG_PERIODS:
        return (REG_PERIODS - period) * QUARTER_S + min(clock_sec, QUARTER_S)
    if period < 1:
        return REG_PERIODS * QUARTER_S
    return min(clock_sec, OT_S)


def _seg(t: float):
    """(mu_margin, var_margin, mu_total, var_total, mu_home, mu_away, var_team) over t seconds."""
    return (
        2 * H * t,
        2 * A * t * (1 - RHO),
        2 * R * t,
        2 * A * t * (1 + RHO),
        (R + H) * t,
        (R - H) * t,
        A * t,
    )


def _ot_k_weights(q_tie: float):
    """P(K = k | regulation/current segment tied) for k = 1..MAX_OT OTs, renormalised."""
    w = [q_tie ** (k - 1) * (1 - q_tie) for k in range(1, MAX_OT + 1)]
    s = sum(w)
    return [x / s for x in w]


def _p_team_total(state: dict, line, side: str) -> float:
    t = seconds_remaining(state["period"], state["clock_sec"])
    hs, as_ = float(state["home_score"]), float(state["away_score"])
    mM, vM, mT, vT, mH, mA, vTeam = _seg(t)
    oM, ovM, oT, ovT, oH, oA, ovTeam = _seg(OT_S)
    d_mu = hs - as_ + mM
    p_tie = _band(d_mu, vM)
    q_tie = _band(oM, ovM)
    c = float(line) - 0.5
    t_mu = hs + as_ + mT
    if side == "home":
        team_mu, o_team = hs + mH, oH
    else:
        team_mu, o_team = as_ + mA, oA
    # Given tie (D=0) and equal team variances, H = A = T/2 and T is independent of D.
    p = _gt(c, team_mu, vTeam) - p_tie * _gt(c, t_mu / 2, vT / 4)
    for k, w in enumerate(_ot_k_weights(q_tie), start=1):
        p += p_tie * w * _gt(c, t_mu / 2 + k * o_team, vT / 4 + k * ovTeam)
    return min(1.0, max(0.0, p))


def live_p(state: dict, market_type: str, line, side: str) -> float:
    """Probability that the named team finishes strictly above (line - 0.5). TEAMTOTAL only."""
    m = market_type.upper()
    s = side.lower()
    if m != "TEAMTOTAL":
        raise ValueError(f"{RULE_ID} supports TEAMTOTAL only, got {market_type!r}")
    if s not in ("home", "away"):
        raise ValueError(f"TEAMTOTAL side must be 'home' or 'away', got {side!r}")
    if line is None:
        raise ValueError("TEAMTOTAL requires a numeric line")
    return _p_team_total(state, line, s)
