"""CLA-500 cross-sport "catchable target rate" shadow prototype.

UNEXECUTED: python3 was refused in the runner that wrote this file. Every number
in the CLA-500 report came from the inline jq programs listed in README.md.
Run test_conv_decomp_shadow.py first; its expected values are hand-derived from
the formulas below, not from a Python run.

Idea carried across sports: a counting stat = opportunities x conversion.
  NFL / NCAAF receptions   = targets       x catch rate      ("catchable target rate")
  NBA threes made          = 3PA           x 3P%
  NHL shots on goal        = shot attempts x on-net share   (CLA-068 NHL-01)
  NHL goals                = SOG           x shooting %
  NHL team total goals     = team SOG      x team shooting %
  MLB hits (design only)   = balls in play x (1 - out rate)  (+ HR, K excluded)
  NCAAB threes (research)  = 3PA           x 3P%

The module does three things, all research/shadow only:
  1. decomposed_mean(): volume x shrunk conversion, the model-hygiene baseline.
  2. conversion_luck_z(): how far the raw as-of conversion sits from its shrunk value.
  3. shadow_row(): one row of schema cla500.conv.v1 for a candidate leg, carrying a
     lint flag when an in-house rating built on a raw per-game rate disagrees with
     the decomposed mean by more than RATE_BIAS_TOL, and a post-mortem miss class.

It never changes a probability, never places or blocks a leg, and reads no database.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict
from typing import Optional

SCHEMA = "cla500.conv.v1"

# Shrinkage weights (prior-sample equivalents, in opportunity units). Set a priori;
# NCAAF/NBA values are the ones tested in CLA-500, NHL values are CLA-068's.
SHRINK_K = {
    ("ncaaf", "receptions"): 20.0,    # targets
    ("nfl", "receptions"): 47.0,      # targets, WR (CLA-050 / CLA-129); TE uses 195
    ("nba", "threes"): 200.0,         # 3PA
    ("ncaab", "threes"): 200.0,       # 3PA, untested here
    ("nhl", "sog"): 450.0,            # attempts: CLA-068 used 150 blocked + 300 missed
    ("nhl", "goals"): 200.0,          # SOG
    ("nhl", "team_goals"): 400.0,     # team SOG, untested constant
    ("mlb", "hits"): 300.0,           # BIP, untested constant (design only)
}

RATE_BIAS_TOL = 0.10      # |raw-rate rating / decomposed - 1| above this -> lint flag
MIN_GAMES = 5             # as-of games before any flag is emitted
MIN_OPPS = 30             # as-of opportunities before any flag is emitted
VOLUME_COLLAPSE = 0.75    # realised opportunities below 75% of expected -> VOLUME miss


@dataclass
class AsOf:
    """Season-to-date counts from games strictly before the prediction timestamp."""
    games: int
    opps: float          # targets / 3PA / attempts / SOG / BIP
    conv: float          # receptions / 3PM / SOG / goals / hits
    league_rate: float   # as-of league conversion rate for the same position group


def shrunk_rate(a: AsOf, k: float) -> float:
    return (a.conv + k * a.league_rate) / (a.opps + k)


def decomposed_mean(a: AsOf, k: float, volume_mult: float = 1.0) -> Optional[float]:
    """Expected count = opportunities per game x shrunk conversion.

    volume_mult carries any opponent / pace / minutes adjustment the caller already
    applies to volume; conversion is never adjusted by opponent here (CLA-068 found
    the opponent-blocking term not incremental to production).
    """
    if a.games <= 0:
        return None
    return (a.opps / a.games) * volume_mult * shrunk_rate(a, k)


def raw_rate_mean(a: AsOf) -> Optional[float]:
    if a.games <= 0:
        return None
    return a.conv / a.games


def conversion_luck_z(a: AsOf, k: float) -> Optional[float]:
    """(raw conversion - shrunk conversion) in binomial SD units at the as-of sample."""
    if a.opps <= 0:
        return None
    raw = a.conv / a.opps
    p = a.league_rate
    sd = math.sqrt(max(p * (1.0 - p), 1e-9) / a.opps)
    return (raw - shrunk_rate(a, k)) / sd


def tercile(raw_conv: float, cut_lo: float, cut_hi: float) -> str:
    """Fixed cuts from an earlier window (never from the scored window)."""
    if raw_conv < cut_lo:
        return "T1cold"
    if raw_conv < cut_hi:
        return "T2mid"
    return "T3hot"


def poisson_ge(lam: float, k: int) -> float:
    """P(X >= k) for Poisson(lam). Used only for the lint comparison, not for pricing."""
    if k <= 0:
        return 1.0
    term = math.exp(-lam)
    cdf = term
    for j in range(1, k):
        term *= lam / j
        cdf += term
    return max(0.0, 1.0 - cdf)


def miss_class(expected_opps: float, realised_opps: float, expected_rate: float,
               realised_conv: float, realised_opps_for_rate: float) -> str:
    """Post-mortem attribution for a missed YES floor (CLA-408 layout, all sports).

    VOLUME      realised opportunities < VOLUME_COLLAPSE x expected
    CONVERSION  volume held but conversion fell more than 1 binomial SD below expected
    OTHER       neither (yardage per catch, game script inside the count, voids)
    """
    if expected_opps > 0 and realised_opps < VOLUME_COLLAPSE * expected_opps:
        return "VOLUME"
    n = max(realised_opps_for_rate, 1e-9)
    sd = math.sqrt(max(expected_rate * (1.0 - expected_rate), 1e-9) / n)
    if realised_conv / n < expected_rate - sd:
        return "CONVERSION"
    return "OTHER"


@dataclass
class ShadowRow:
    schema: str
    sport: str
    stat: str
    ticker: Optional[str]
    player: str
    game_id: str
    side: str                 # yes / no
    rung: int
    asof_ts: str              # prediction timestamp; every count is strictly before it
    games: int
    opps_per_game: float
    raw_conv: float
    shrunk_conv: float
    conv_luck_z: Optional[float]
    conv_tercile: str
    decomposed_mean: Optional[float]
    raw_rate_mean: Optional[float]
    inhouse_mean: Optional[float]      # whatever the in-house rating used, if known
    inhouse_rate_bias: Optional[float] # inhouse_mean / decomposed_mean - 1
    lint_model_rate_bias: bool
    mid: Optional[float]
    ask: Optional[float]
    action: str               # always "SHADOW_ONLY"
    result: Optional[int] = None       # filled only after settlement, never pre-bet
    miss_class: Optional[str] = None


def shadow_row(sport: str, stat: str, player: str, game_id: str, side: str, rung: int,
               asof_ts: str, a: AsOf, cuts: tuple, ticker: Optional[str] = None,
               inhouse_mean: Optional[float] = None, mid: Optional[float] = None,
               ask: Optional[float] = None, volume_mult: float = 1.0) -> Optional[ShadowRow]:
    k = SHRINK_K.get((sport, stat))
    if k is None:
        raise ValueError(f"no shrinkage constant for {(sport, stat)}")
    if a.games < MIN_GAMES or a.opps < MIN_OPPS:
        return None
    dm = decomposed_mean(a, k, volume_mult)
    rm = raw_rate_mean(a)
    bias = None
    if inhouse_mean is not None and dm:
        bias = inhouse_mean / dm - 1.0
    raw = a.conv / a.opps
    sc = shrunk_rate(a, k)
    tval = sc if (sport, stat) in TERCILE_ON_SHRUNK else raw
    return ShadowRow(
        schema=SCHEMA, sport=sport, stat=stat, ticker=ticker, player=player,
        game_id=game_id, side=side, rung=rung, asof_ts=asof_ts, games=a.games,
        opps_per_game=a.opps / a.games, raw_conv=raw, shrunk_conv=sc,
        conv_luck_z=conversion_luck_z(a, k), conv_tercile=tercile(tval, *cuts),
        decomposed_mean=dm, raw_rate_mean=rm, inhouse_mean=inhouse_mean,
        inhouse_rate_bias=bias,
        lint_model_rate_bias=(bias is not None and abs(bias) > RATE_BIAS_TOL),
        mid=mid, ask=ask, action="SHADOW_ONLY",
    )


def to_dict(row: ShadowRow) -> dict:
    return asdict(row)


# NCAAF cuts were measured on the k=20 shrunk catch rate; NHL cuts on CLA-068's shrunk
# on-net share (1 - bh - mh, separate 150/300 shrinkage, so the single k here is only an
# approximation of it). NBA cuts are on the raw as-of 3P%.
TERCILE_ON_SHRUNK = {("ncaaf", "receptions"), ("nhl", "sog")}

# Fixed tercile cuts measured in CLA-500 (feature-only order statistics or earlier windows).
CUTS = {
    ("nba", "threes"): (0.32432432432432434, 0.38461538461538464),
    ("ncaaf", "receptions"): (0.5972718671152228, 0.6560030531609194),  # shrunk k=20 cuts
    ("nhl", "sog"): (0.4517494212319028, 0.511319020079832),            # 1-bh-mh, tune window
}
