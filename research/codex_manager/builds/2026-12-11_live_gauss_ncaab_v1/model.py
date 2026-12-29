"""live_gauss_ncaab_v1 -- frozen Gaussian clock model for NCAAB live legs (PAPER ONLY).

Spec: research/live_game/PREREG_live_gauss_v1.md, section "Specification", item 1 (Gaussian family), NCAAB only.
Params: params.json next to this file (sha256 pinned in FREEZE.json). Pure function; no I/O except loading params once.

Model. Seconds remaining t in the CURRENT segment (regulation = 2 x 1200 s; each OT = 300 s).
Remaining points to the end of the segment for team i: R_i ~ Normal(r_i * t, a * t), r_home = r + h, r_away = r - h,
corr(R_home, R_away) = rho (residual correlation fit on training snapshots).
  remaining margin (home-away) ~ N(2 h t, 2 a t (1 - rho)); remaining total ~ N(2 r t, 2 a t (1 + rho));
  with equal variances these two are uncorrelated, so (jointly Gaussian) independent.
End-of-segment tie := end margin D in (-0.5, 0.5). A tie goes to OT, simulated from the same family with t = 300 s
(margin and total of an OT from the same formulas, starting tied). Repeated OTs are geometric (truncated at MAX_OT extra OTs).
Markets (line N, Kalshi-style integer strike; "x > N - 0.5"):
  ML        P(final margin of `side` > 0)
  SPREAD    P(final margin of `side` > N - 0.5)
  TOTAL     side "over": P(final total > N - 0.5); "under" = 1 - over
  TEAMTOTAL P(final points of `side` > N - 0.5)
state = {"period": int (1, 2 = halves; 3+ = OT), "clock_sec": seconds left in period, "home_score": int, "away_score": int}
side  = "home" | "away" (ML, SPREAD, TEAMTOTAL), "over" | "under" (TOTAL).  Returns raw p in [0, 1] (no clipping).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

RULE_ID = "live_gauss_ncaab_v1"
REG_PERIODS, HALF_S, OT_S = 2, 1200.0, 300.0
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
    if period <= 1:
        return min(clock_sec, HALF_S) + HALF_S
    if period == 2:
        return min(clock_sec, HALF_S)
    return min(clock_sec, OT_S)


def _seg(t: float):
    """(mu_margin, var_margin, mu_total, var_total, mu_home, mu_away, var_team) of remaining points over t seconds."""
    return (2 * H * t, 2 * A * t * (1 - RHO), 2 * R * t, 2 * A * t * (1 + RHO), (R + H) * t, (R - H) * t, A * t)


def _ot_k_weights(q_tie: float):
    """P(K = k | regulation/current segment tied) for k = 1..MAX_OT OTs, renormalised."""
    w = [q_tie ** (k - 1) * (1 - q_tie) for k in range(1, MAX_OT + 1)]
    s = sum(w)
    return [x / s for x in w]


def _p_home_final(state: dict, market: str, line):
    t = seconds_remaining(state["period"], state["clock_sec"])
    hs, as_ = float(state["home_score"]), float(state["away_score"])
    mM, vM, mT, vT, mH, mA, vTeam = _seg(t)
    oM, ovM, oT, ovT, oH, oA, ovTeam = _seg(OT_S)
    d_mu = hs - as_ + mM                     # end-of-segment margin mean
    p_tie = _band(d_mu, vM)
    q_tie = _band(oM, ovM)                   # an OT started tied ends tied
    q_win = _gt(0.5, oM, ovM)
    q_loss = max(0.0, 1.0 - q_tie - q_win)

    if market == "ML":                       # home wins
        p_ot_home = q_win / (q_win + q_loss) if (q_win + q_loss) > 0 else 0.5
        return _gt(0.5, d_mu, vM) + p_tie * p_ot_home

    if market == "SPREAD":                   # home final margin > N - 0.5
        c = float(line) - 0.5
        p_reg = _gt(c, d_mu, vM) - (p_tie if c <= -0.5 else 0.0)
        # tied -> decisive OT margin: OT margin conditioned on not tying
        p_ot = (_gt(c, oM, ovM) - (q_tie if c <= -0.5 else 0.0)) / max(1e-12, 1.0 - q_tie)
        return p_reg + p_tie * p_ot

    if market == "TOTAL":                    # final total > N - 0.5
        c = float(line) - 0.5
        t_mu = hs + as_ + mT
        p = (1 - p_tie) * _gt(c, t_mu, vT)   # total independent of margin (equal variances)
        for k, w in enumerate(_ot_k_weights(q_tie), start=1):
            p += p_tie * w * _gt(c, t_mu + k * oT, vT + k * ovT)
        return p

    if market == "TEAMTOTAL_HOME":           # home final points > N - 0.5
        c = float(line) - 0.5
        h_mu = hs + mH
        t_mu = hs + as_ + mT
        # P(H > c, no tie) ~= P(H > c) - p_tie * P(H > c | tie); given tie H = T/2 (T independent of tie event)
        p = _gt(c, h_mu, vTeam) - p_tie * _gt(c, t_mu / 2, vT / 4)
        for k, w in enumerate(_ot_k_weights(q_tie), start=1):
            p += p_tie * w * _gt(c, t_mu / 2 + k * oH, vT / 4 + k * ovTeam)
        return min(1.0, max(0.0, p))

    if market == "TEAMTOTAL_AWAY":
        c = float(line) - 0.5
        a_mu = as_ + mA
        t_mu = hs + as_ + mT
        p = _gt(c, a_mu, vTeam) - p_tie * _gt(c, t_mu / 2, vT / 4)
        for k, w in enumerate(_ot_k_weights(q_tie), start=1):
            p += p_tie * w * _gt(c, t_mu / 2 + k * oA, vT / 4 + k * ovTeam)
        return min(1.0, max(0.0, p))
    raise ValueError(f"unsupported market {market!r}")


def live_p(state: dict, market_type: str, line, side: str) -> float:
    """Probability that the named side of the leg wins. Pure; see module docstring."""
    m = market_type.upper()
    s = side.lower()
    if m == "TOTAL":
        if s not in ("over", "under"):
            raise ValueError("TOTAL side must be over/under")
        p = _p_home_final(state, "TOTAL", line)
        return p if s == "over" else 1.0 - p
    if s not in ("home", "away"):
        raise ValueError("side must be home/away")
    if m == "TEAMTOTAL":
        return _p_home_final(state, "TEAMTOTAL_HOME" if s == "home" else "TEAMTOTAL_AWAY", line)
    if m == "ML":
        p_home = _p_home_final(state, "ML", None)
        return p_home if s == "home" else 1.0 - p_home
    if m == "SPREAD":
        if s == "home":
            return _p_home_final(state, "SPREAD", line)
        # integer margins: away margin > N - 0.5  <=>  home margin <= -N  <=>  not(home margin > (1 - N) - 0.5)
        return 1.0 - _p_home_final(state, "SPREAD", 1 - float(line))
    raise ValueError(f"unsupported market {market_type!r}")
