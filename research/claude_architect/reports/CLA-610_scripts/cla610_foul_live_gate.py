"""CLA-610 shadow prototype: foul-trouble state x live state / steam / news gate (NBA).

RESEARCH ONLY. Never executed (python3 is refused in the Claude Architect parallel
runner); constants are copied from the jq runs in this folder (p3_wf.json, report
sections 3.1-3.8). Writes nothing, places nothing, sends nothing. Produces
`cla610.ft_live.v1` shadow rows for a caller to log.

Policy encoded (see report section 4):
  * Foul-trouble state never shifts a leg probability (pre-game, news, steam, live).
  * Pre-game FT_HI is a tie-break only.
  * Live: hard veto of new YES legs on T4 (4+ fouls by half) and P5 (5 fouls, >6:00 left).
  * Live re-price (shadow) uses a fitted second-half share, not 0.5, and is capped at
    the live Kalshi mid when one exists (model >> ask = model error, CLA-075).
  * Stale or unsynced tape -> HOLD, never "assume clean".
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict
from typing import Optional

SCHEMA = "cla610.ft_live.v1"

# Walk-forward constants (train Dec 3-14 2026, p3_wf.json)
S_MK_HALF = {"player_points": 0.4917, "player_rebounds": 0.4753, "player_assists": 0.4805}
FT_HI_RATE = 0.15
FT_HI_MIN_PRIOR = 8
P5_MIN_SEC_LEFT = 360          # 6:00 of game time
TAPE_MAX_PLAY_AGE_S = 60
TAPE_MAX_FETCH_AGE_S = 60
NBA_REG_SEC = 2880

# ESPN play types counted as personal fouls; 'Offensive Foul Turnover' duplicates 'Offensive Foul'
FOUL_TYPES_EXCLUDE = {"Offensive Foul Turnover"}


@dataclass
class Tape:
    fetched_age_s: float
    last_play_age_s: Optional[float]
    sb_pbp_mismatch: Optional[bool]
    period: int
    sec_remaining: float          # game seconds left in regulation
    is_halftime: bool = False
    is_period_break: bool = False


@dataclass
class Leg:
    ticker: str
    player_id: str
    market: str                   # player_points | player_rebounds | player_assists
    side: str                     # yes | no
    rung: int
    pre_mean: float
    pre_sd: float
    mid_now: Optional[float] = None


@dataclass
class AsOf:
    ftr: Optional[float]
    n_prior: int
    asof_last_game_date: Optional[str]
    player_last_game_date: Optional[str]


@dataclass
class ShadowRow:
    schema: str
    phase: str
    ticker: str
    player_id: str
    market: str
    side: str
    rung: int
    ft_hi: bool
    stale_player_window: bool
    tm_out: bool
    move_6h_c: Optional[float]
    f_now: Optional[int]
    live_ft_state: str
    tape_sync: Optional[bool]
    stat_so_far: Optional[int]
    need: Optional[int]
    p_live_v0: Optional[float]
    p_live_v1: Optional[float]
    action: str
    shadow_only: bool = True
    tags: list = field(default_factory=list)


# ---------------------------------------------------------------- math helpers
def phi_cdf(x: float) -> float:
    """Abramowitz-Stegun 26.2.17, identical to the jq Phi used in the report."""
    z = abs(x)
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    c = 1.0 - math.exp(-z * z / 2.0) / 2.5066282746 * poly
    return c if x >= 0 else 1.0 - c


def poisson_ge(n: int, lam: float) -> float:
    if n <= 0:
        return 1.0
    s, term = 0.0, math.exp(-lam)
    for i in range(n):
        s += term
        term *= lam / (i + 1)
    return 1.0 - s


def rest_prob_yes(market: str, need: int, mean: float, sd: float, share: float) -> float:
    """P(rest-of-game stat >= need). Points: normal; rebounds/assists: Poisson."""
    if need <= 0:
        return 1.0
    mu = mean * share
    if market == "player_points":
        sig = max(1.0, sd * math.sqrt(share))
        return 1.0 - phi_cdf((need - 0.5 - mu) / sig)
    return poisson_ge(need, mu)


# ---------------------------------------------------------------- classifiers
def tape_sync(t: Tape) -> bool:
    if t.fetched_age_s is None or t.fetched_age_s > TAPE_MAX_FETCH_AGE_S:
        return False
    if t.sb_pbp_mismatch is None or t.sb_pbp_mismatch:
        return False
    if t.is_period_break:
        return True               # breaks: play age is large by construction
    return t.last_play_age_s is not None and t.last_play_age_s <= TAPE_MAX_PLAY_AGE_S


def classify_state(fouls_by_period: list, period: int, sec_remaining: float, fouled_out: bool) -> str:
    q = (list(fouls_by_period) + [0] * 5)[:5]
    total = sum(q)
    if fouled_out or total >= 6:
        return "FO"
    if total >= 5 and sec_remaining > P5_MIN_SEC_LEFT:
        return "P5"
    if period >= 3 or (period == 2 and sec_remaining <= NBA_REG_SEC / 2):
        h1 = q[0] + q[1]
        if h1 >= 4:
            return "T4"
        if h1 == 3:
            return "T3"
    if period >= 2 and q[0] >= 2:
        return "T2Q1"
    return "C"


def remaining_share(market: str, t: Tape) -> float:
    if t.is_halftime:
        return S_MK_HALF[market]
    # outside halftime: linear in game time, scaled by the fitted halftime bias
    frac = max(0.0, t.sec_remaining) / NBA_REG_SEC
    return frac * (S_MK_HALF[market] / 0.5)


# ---------------------------------------------------------------- gates
def pregame_tag(asof: AsOf) -> dict:
    ft_hi = bool(asof.ftr is not None and asof.ftr >= FT_HI_RATE and asof.n_prior >= FT_HI_MIN_PRIOR)
    stale = bool(asof.asof_last_game_date and asof.player_last_game_date
                 and asof.asof_last_game_date < asof.player_last_game_date)
    return {"ft_hi": ft_hi, "stale_player_window": stale, "action": "TIEBREAK" if ft_hi else "NONE"}


def live_gate(leg: Leg, asof: AsOf, tape: Tape, fouls_by_period: list, pbp_fouls: int,
              box_fouls: int, fouled_out: bool, stat_so_far: int, phase: str,
              tm_out: bool = False, move_6h_c: Optional[float] = None) -> ShadowRow:
    pre = pregame_tag(asof)
    base = dict(schema=SCHEMA, phase=phase, ticker=leg.ticker, player_id=leg.player_id,
                market=leg.market, side=leg.side, rung=leg.rung, ft_hi=pre["ft_hi"],
                stale_player_window=pre["stale_player_window"], tm_out=tm_out, move_6h_c=move_6h_c)
    sync = tape_sync(tape)
    if not sync:
        return ShadowRow(**base, f_now=None, live_ft_state="UNKNOWN", tape_sync=False, stat_so_far=None,
                         need=None, p_live_v0=None, p_live_v1=None, action="HOLD_STALE")
    if pbp_fouls != box_fouls:
        return ShadowRow(**base, f_now=pbp_fouls, live_ft_state="UNKNOWN", tape_sync=True,
                         stat_so_far=stat_so_far, need=None, p_live_v0=None, p_live_v1=None,
                         action="HOLD_STALE", tags=["FOUL_COUNT_MISMATCH"])
    state = classify_state(fouls_by_period, tape.period, tape.sec_remaining, fouled_out)
    need = leg.rung - stat_so_far
    if leg.side == "yes" and state in ("T4", "P5"):
        action = "VETO_" + state
    else:
        action = "TIEBREAK" if pre["ft_hi"] else "NONE"
    share_v1 = remaining_share(leg.market, tape)
    share_v0 = max(0.0, tape.sec_remaining) / NBA_REG_SEC
    py0 = rest_prob_yes(leg.market, need, leg.pre_mean, leg.pre_sd, share_v0)
    py1 = rest_prob_yes(leg.market, need, leg.pre_mean, leg.pre_sd, share_v1)
    p0 = py0 if leg.side == "yes" else 1.0 - py0
    p1 = py1 if leg.side == "yes" else 1.0 - py1
    if leg.mid_now is not None:
        p1 = min(p1, leg.mid_now)   # never exceed the live market anchor
    return ShadowRow(**base, f_now=sum(fouls_by_period), live_ft_state=state, tape_sync=True,
                     stat_so_far=stat_so_far, need=need, p_live_v0=round(p0, 4),
                     p_live_v1=round(p1, 4), action=action)


def postmortem_tag(hit: int, side: str, state_any_early: bool, final_pf: int, minutes: float, b10: float) -> str:
    """CLA-236 tags plus FOUL_OUT; min_short = b10 - minutes >= 6."""
    if hit == 1:
        return "HIT"
    min_short = (b10 - minutes) >= 6
    if final_pf >= 6:
        return "FOUL_OUT"
    if state_any_early and min_short:
        return "FOUL_BENCH"
    if state_any_early:
        return "FOUL_NO_MIN_LOSS"
    if min_short:
        return "MIN_SHORT_NO_FOUL"
    return "OTHER"


def _selfcheck() -> None:
    """Desk checks only (not run in the worker). Expected values from report section 2/3."""
    assert abs(phi_cdf(0.0) - 0.5) < 1e-6
    assert abs(poisson_ge(1, 1.0) - (1 - math.exp(-1))) < 1e-12
    half = Tape(10, 300, False, 2, 1440, is_halftime=True, is_period_break=True)
    assert classify_state([1, 2, 0, 0, 0], 3, 1440, False) == "T3"
    assert classify_state([2, 2, 0, 0, 0], 3, 1440, False) == "T4"
    assert classify_state([2, 1, 2, 0, 0], 4, 600, False) == "P5"
    assert classify_state([2, 0, 0, 0, 0], 2, 2000, False) == "T2Q1"
    leg = Leg("KX-TEST", "1", "player_rebounds", "yes", 8, 9.0, 3.0, None)
    a = AsOf(0.2, 20, "2026-12-25", "2026-12-25")
    r = live_gate(leg, a, half, [2, 2, 0, 0, 0], 4, 4, False, 4, "HALF")
    assert r.action == "VETO_T4" and r.ft_hi
    stale = Tape(10, 30, True, 2, 900)
    assert live_gate(leg, a, stale, [0, 0, 0, 0, 0], 0, 0, False, 2, "Q2").action == "HOLD_STALE"


if __name__ == "__main__":
    _selfcheck()
    print("selfcheck ok (shadow only)")
