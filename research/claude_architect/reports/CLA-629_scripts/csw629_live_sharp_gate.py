"""CLA-629 prototype: CSW % (MLB-01) x live state x sharp steam x news gate.

RESEARCH / SHADOW ONLY. Not wired to any placer. Never sends orders or RFQs.
NOT EXECUTED in the CLA-629 runner (python3 was refused). The jq stage that
produced `shadow_cla629_2026_replay.jsonl` is the executed reference; this port
mirrors it (see README.md, program S1) and adds the live re-price that the jq
replay could not test (no pitch-level live tape on disk for more than one day).

Schema: cla629.mlb01.live_sharp.leg.v1
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

SCHEMA = "cla629.mlb01.live_sharp.leg.v1"

# ---- constants measured in CLA-629 (see report sections 2-5) ----
SIGMA_DAY_CSW = 0.0121      # upper bound, starters with 15+ prior starts (2023-26)
SIGMA_DAY_K = 0.0448        # upper bound on same-start K/PA form (2023-26)
BETA_KPA_PER_CSW = 1.28     # same-start slope, an upper bound on the causal slope
CSW_LIVE_WEIGHT_CAP = 0.04  # reported, never used to move a price
STALE_QUOTE_MIN = 90        # last Kalshi quote older than this before first pitch -> REQUOTE
STEAM_FLAG_C = 4            # |mid_pre - mid_6h| >= 4c -> STEAM_4C tag (pass-through 1:1)
IL_RETURN_MIN_DAYS, IL_RETURN_MAX_DAYS = 15, 60
OPENER_MAX_REST = 4


@dataclass
class LegQuote:
    slate_date: str
    game_pk: int
    pitcher_id: int
    rung: int                    # YES = pitcher records >= rung strikeouts
    bid: float
    ask: float
    mid_6h: Optional[float]      # (bid_6h + ask_6h) / 2, None if no 6h candle
    quote_ts: float              # unix seconds of last pre-game quote
    first_pitch_ts: float        # latest listed commence/first-pitch time
    rest_days: Optional[int]     # days since the pitcher's previous appearance
    swstr_asof: Optional[float]  # strictly prior season swinging-strike rate
    csw_asof: Optional[float]
    k_rate_asof: Optional[float]
    bf_exp: Optional[float]
    probable_changed: bool = False   # probable pitcher changed / market reopened
    book_k_line_move: Optional[float] = None  # Odds API consensus K-line move (2027+), runs of K


@dataclass
class GateRow:
    schema: str
    slate_date: str
    game_pk: int
    pitcher_id: int
    rung: int
    side: str
    p_leg: float
    mid_pre: float
    width_c: int
    move_6h_c: Optional[int]
    quote_age_min: float
    flags: list = field(default_factory=list)
    action: str = "ELIGIBLE_AT_PRE_MID"
    csw_live_weight_cap: float = CSW_LIVE_WEIGHT_CAP
    prot_status: str = "NO_MLB_PROT_K_SERIES_SHADOW_ONLY"


def month_is_september(slate_date: str) -> bool:
    return slate_date[5:7] in ("09", "10")


def pregame_gate(q: LegQuote) -> GateRow:
    """Mirror of jq stage S1. The leg probability is always the latest mid."""
    mid = (q.bid + q.ask) / 2.0
    side = "no" if mid <= 0.15 else "yes"
    p_leg = 1.0 - mid if side == "no" else mid
    age = (q.first_pitch_ts - q.quote_ts) / 60.0
    mv = None if q.mid_6h is None else round((mid - q.mid_6h) * 100)
    flags = []
    if age > STALE_QUOTE_MIN:
        flags.append("STALE_QUOTE")
    if mv is not None and abs(mv) >= STEAM_FLAG_C:
        flags.append("STEAM_4C")
    if q.rest_days is not None and IL_RETURN_MIN_DAYS <= q.rest_days <= IL_RETURN_MAX_DAYS:
        flags.append("IL_RETURN")
    if q.rest_days is not None and q.rest_days <= OPENER_MAX_REST:
        flags.append("OPENER_OR_BULLPEN")
    if month_is_september(q.slate_date):
        flags.append("SEPTEMBER")
    if q.swstr_asof is None:
        flags.append("NO_CSW_READING")
    if q.probable_changed:
        flags.append("PROBABLE_CHANGED")

    # precedence matches the jq stage; PROBABLE_CHANGED is an addition for live use
    if q.probable_changed:
        action = "RESET_REQUOTE"
    elif age > STALE_QUOTE_MIN:
        action = "REQUOTE"
    elif q.rest_days is not None and q.rest_days <= OPENER_MAX_REST:
        action = "SKIP_ROLE"
    elif q.swstr_asof is None:
        action = "SHADOW_NO_READING"
    else:
        action = "ELIGIBLE_AT_PRE_MID"
    return GateRow(SCHEMA, q.slate_date, q.game_pk, q.pitcher_id, q.rung, side,
                   p_leg, mid, int(round((q.ask - q.bid) * 100)), mv, age, flags, action)


# ---------------- live in-game re-price (spec; untested at scale) ----------------

def shrink_weight(sigma_day: float, p: float, n: float) -> float:
    """Posterior weight on the in-game rate after n trials (normal-normal)."""
    if n <= 0:
        return 0.0
    noise = p * (1.0 - p) / n
    return sigma_day ** 2 / (sigma_day ** 2 + noise)


def live_k_rate(k_rate_pre: float, k_so_far: int, bf_so_far: int,
                csw_pre: Optional[float] = None, csw_so_far: Optional[float] = None,
                pitches_so_far: int = 0) -> dict:
    """Live strikeout rate per batter. CSW enters as a reported tag only."""
    w_k = shrink_weight(SIGMA_DAY_K, k_rate_pre, bf_so_far)
    obs = k_so_far / bf_so_far if bf_so_far > 0 else k_rate_pre
    rate = (1.0 - w_k) * k_rate_pre + w_k * obs
    csw_shift_kpa = None
    if csw_pre is not None and csw_so_far is not None and pitches_so_far > 0:
        w_c = shrink_weight(SIGMA_DAY_CSW, csw_pre, pitches_so_far)
        csw_shift_kpa = BETA_KPA_PER_CSW * w_c * (csw_so_far - csw_pre)  # upper bound, not applied
    return {"k_rate_live": rate, "w_k": w_k, "csw_shift_kpa_upper_bound": csw_shift_kpa}


def binom_sf(need: int, n: int, p: float) -> float:
    """P(X >= need), X ~ Binomial(n, p)."""
    if need <= 0:
        return 1.0
    if need > n:
        return 0.0
    return sum(math.comb(n, j) * p ** j * (1 - p) ** (n - j) for j in range(need, n + 1))


def live_floor_prob(rung: int, k_so_far: int, rate: float, bf_remaining_pmf: dict) -> float:
    """P(final K >= rung) given a pmf over remaining batters faced (from a leash model:
    pitch count, score, inning, manager hook index). The leash pmf, not CSW, carries
    most of the live information."""
    need = rung - k_so_far
    return sum(pr * binom_sf(need, int(b), rate) for b, pr in bf_remaining_pmf.items())


def steam_tag(move_c: Optional[int], book_move: Optional[float]) -> str:
    """Pass-through rule: the latest Kalshi mid already contains the move (beta ~1).
    Book K-line steam (2027 Odds API) is logged; credit only downward moves at 0.85 per
    CLA-090 once a K-leg forward test exists."""
    if move_c is None:
        return "NO_6H_QUOTE"
    if move_c <= -STEAM_FLAG_C:
        return "STEAM_DOWN"
    if move_c >= STEAM_FLAG_C:
        return "STEAM_UP"
    return "FLAT"
