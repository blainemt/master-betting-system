"""CLA-596 prototype: QB scramble x man coverage, live and sharp-market integration.

Status: research prototype. NOT EXECUTED (python3 was refused in the runner that
wrote it). Every number in the report came from the inline jq programs in README.md.
This module does not place orders, does not send or accept RFQs, does not read any
SQLite database, and is not imported by production code. All outputs are shadow rows.

Gates (see report section 5):
  P0  pregame scramble x man      -> p_shift = 0.0 always (five briefs null)
  G1  identity / steam            -> BLOCK on ITT drop >= 2.5 without confirmed starter
                                     (CLA-591); FLAG on drop >= 1.5
  G2  staleness                   -> UNVERIFIED if sharp line > 20 min old in last 3 h,
                                     live state or quote > 60 s old (live_state.check)
  G3  moved-line QB rushing lead  -> shadow haircut, |ITT move| >= 1 with confirmed
                                     starter (logit offset -0.38, shadow only)
  L1  live re-price               -> never use a pregame p after kickoff; halftime /
                                     end-Q3 scaled-ladder p_over with a floor
  L2  live NO-ceiling veto lead   -> shadow FLAG when QB scrambled >= 1 in first half
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict
from typing import Dict, Optional

SCHEMA = "cla596.scramble_live.v1"
RUNGS = (10, 15, 20, 25, 30, 40, 50, 60)

# Thresholds fixed in the report. Changing any of them is a new version that must be
# logged in the multiple-testing ledger.
STEAM_ALARM = -2.5          # ITT points, open (2-8 days out) to now
STEAM_WATCH = -1.5
MOVED_ABS = 1.0             # |ITT move| for the G3 lead
G3_LOGIT_OFFSET = -0.38     # mean of season fits (-0.56 on 2022, -0.199 on 2023)
SHARP_MAX_AGE_MIN = 20.0    # last 3 h before kickoff
LIVE_MAX_AGE_S = 60.0       # matches live_state.check
HALF_SCALE = 2.0            # remaining-yards scale at halftime (time fraction 0.5)
Q3_SCALE = 4.0              # end of Q3 (time fraction 0.25)
LIVE_OVER_FLOOR = {"H2": 0.020, "Q4": 0.030}   # min p_over while need <= 25 yd
MAN_Z_HEAVY = 0.43          # prior-season man z tercile cut (CLA-317/411)


def _clip(p: float) -> float:
    return min(max(p, 1e-3), 1 - 1e-3)


def logit(p: float) -> float:
    p = _clip(p)
    return math.log(p / (1 - p))


def inv_logit(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def ladder_p(ladder: Dict[int, float], x: float) -> float:
    """P(full-game QB rushing yards >= x) from a pregame rung ladder.

    Logit-linear interpolation between rungs, anchored at (0, 0.995), and linear
    logit extrapolation past 60 from the 50-60 slope. Mirrors jq `lp` exactly.
    """
    if x <= 0:
        return 1.0
    pts = [(0, 0.995)] + [(k, ladder[k]) for k in RUNGS]
    if x >= 60:
        a, b = logit(pts[-2][1]), logit(pts[-1][1])
        return inv_logit(b + (b - a) / 10.0 * (x - 60))
    for (u0, u1), (v0, v1) in zip(pts, pts[1:]):
        if u0 <= x < v0:
            lu, lv = logit(u1), logit(v1)
            return inv_logit(lu + (lv - lu) * (x - u0) / (v0 - u0))
    raise ValueError(x)


def live_p_over(ladder: Dict[int, float], k: int, yards_so_far: float,
                checkpoint: str) -> float:
    """L1: in-game P(final >= k) for an alive rung (yards_so_far < k)."""
    if yards_so_far >= k:
        return 1.0
    scale = HALF_SCALE if checkpoint == "H2" else Q3_SCALE
    need = k - yards_so_far
    p = ladder_p(ladder, need * scale)
    if need <= 25:
        p = max(p, LIVE_OVER_FLOOR[checkpoint])
    return p


@dataclass
class PregameCtx:
    qb_name: str
    listed_qb: Optional[str]          # Kalshi/Dabble listing
    expected_qb: Optional[str]        # model's expected starter
    starter_confirmed: bool           # official inactive list / team report
    sr8: Optional[float]              # scrambles per dropback, last 8 (twin)
    scramble_bucket: Optional[str]    # low/mid/high, earlier-season cuts
    opp_man_z_prev: Optional[float]   # prior-season man share z
    itt_open: Optional[float]         # consensus implied team total, 2-8 days out
    itt_now: Optional[float]
    sharp_age_min: Optional[float]    # Pinnacle market_last_update age
    mins_to_kickoff: float


@dataclass
class LiveCtx:
    checkpoint: str                   # "H2" (halftime) or "Q4" (end of Q3)
    yards_so_far: float
    scrambles_1h: int
    margin: Optional[int]             # QB team minus opponent
    state_age_s: float
    quote_age_s: float


@dataclass
class Verdict:
    schema: str = SCHEMA
    action: str = "PASS"              # PASS / FLAG / UNVERIFIED / BLOCK
    reasons: list = field(default_factory=list)
    p_model: Optional[float] = None
    p_shadow: Optional[float] = None
    p_shift_scramble_man: float = 0.0


def _worse(a: str, b: str) -> str:
    order = ["PASS", "FLAG", "UNVERIFIED", "BLOCK"]
    return a if order.index(a) >= order.index(b) else b


def pregame_gate(leg: dict, ctx: PregameCtx) -> Verdict:
    """leg: {market: rush_yds|pass_yds|recv|anytime_td|team|total, side, k, p, ask,
    protected: bool, qb_dependent: bool}."""
    v = Verdict(p_model=leg.get("p"))
    # Standing rule, not a research rule: every YES player prop is *PROT.
    if leg.get("side") == "yes" and leg.get("player_prop") and not leg.get("protected"):
        v.action, v.reasons = "BLOCK", ["YES player prop without *PROT"]
        return v
    # G1 identity
    if ctx.listed_qb and ctx.expected_qb and ctx.listed_qb != ctx.expected_qb:
        v.action = _worse(v.action, "BLOCK")
        v.reasons.append("QB_NOT_EXPECTED (listing differs from model starter)")
    mv = None
    if ctx.itt_open is not None and ctx.itt_now is not None:
        mv = ctx.itt_now - ctx.itt_open
        if leg.get("qb_dependent") and not ctx.starter_confirmed:
            if mv <= STEAM_ALARM:
                v.action = _worse(v.action, "BLOCK")
                v.reasons.append(f"steam alarm ITT {mv:+.1f}")
            elif mv <= STEAM_WATCH:
                v.action = _worse(v.action, "FLAG")
                v.reasons.append(f"steam watch ITT {mv:+.1f}")
    # G2 staleness
    if ctx.mins_to_kickoff <= 180 and (ctx.sharp_age_min is None
                                       or ctx.sharp_age_min > SHARP_MAX_AGE_MIN):
        v.action = _worse(v.action, "UNVERIFIED")
        v.reasons.append("sharp line stale or missing")
    # P0: the topic itself never shifts probability.
    v.p_shift_scramble_man = 0.0
    # G3 shadow haircut (QB rushing YES and rungs only); does not change action.
    if (leg.get("market") == "rush_yds" and mv is not None and abs(mv) >= MOVED_ABS
            and ctx.starter_confirmed and leg.get("p") is not None):
        p_over = leg["p"] if leg.get("side") == "yes" else 1 - leg["p"]
        p_adj = inv_logit(logit(p_over) + G3_LOGIT_OFFSET)
        v.p_shadow = p_adj if leg.get("side") == "yes" else 1 - p_adj
        v.reasons.append("G3 moved-line shadow haircut")
    return v


def live_gate(leg: dict, ladder: Dict[int, float], pre: PregameCtx,
              live: LiveCtx) -> Verdict:
    """Shadow-only in-game check for QB rushing NO ceilings (CLA-591 G1 keeps live
    NFL legs BLOCKED for real tickets until a forward test passes)."""
    v = Verdict(action="BLOCK", reasons=["live NFL legs blocked (CLA-591 G1)"])
    if live.state_age_s > LIVE_MAX_AGE_S or live.quote_age_s > LIVE_MAX_AGE_S:
        v.reasons.append("live state or quote older than 60 s")
    k = int(leg["k"])
    p_over = live_p_over(ladder, k, live.yards_so_far, live.checkpoint)
    v.p_model = 1 - p_over if leg.get("side") == "no" else p_over
    flags = []
    if live.checkpoint == "H2" and live.scrambles_1h >= 1:
        flags.append("L2 scrambled in 1H")
    if (pre.opp_man_z_prev is not None and pre.opp_man_z_prev >= MAN_Z_HEAVY
            and live.scrambles_1h >= 1):
        flags.append("L2b man-heavy and scrambled")
    if live.margin is not None and live.margin >= 7:
        flags.append("L3 leading by 7+ (NO ceiling safer, lead only)")
    v.reasons += flags
    return v


def shadow_row(leg: dict, pre: PregameCtx, verdict: Verdict,
               live: Optional[LiveCtx] = None) -> dict:
    row = {
        "schema": SCHEMA,
        "leg": {k: leg.get(k) for k in ("ticker", "market", "side", "k", "ask", "p",
                                         "protected")},
        "pre": asdict(pre),
        "verdict": asdict(verdict),
    }
    if live is not None:
        row["live"] = asdict(live)
    return row
