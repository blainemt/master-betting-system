#!/usr/bin/env python3
"""Shrinkage and availability guards for synthetic MLB umpire shadow features."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime


HOLDOUT_START = date(2026, 12, 28)
HOLDOUT_END = date(2027, 2, 25)


def is_holdout_date(observation_date: date) -> bool:
    return HOLDOUT_START <= observation_date <= HOLDOUT_END


def require_pre_holdout_date(observation_date: date) -> None:
    if is_holdout_date(observation_date):
        raise ValueError("observation date falls in the reserved holdout window")


def assignment_available(
    assignment_published_at: datetime | None,
    snapshot_at: datetime,
    first_pitch_at: datetime,
) -> bool:
    """Require a published plate assignment strictly before a pregame snapshot."""
    timestamps = (snapshot_at, first_pitch_at)
    if assignment_published_at is not None:
        timestamps += (assignment_published_at,)
    if any(timestamp.tzinfo is None or timestamp.utcoffset() is None
           for timestamp in timestamps):
        raise ValueError("assignment timestamps must be timezone-aware")
    if assignment_published_at is None:
        return False
    return assignment_published_at <= snapshot_at < first_pitch_at


@dataclass(frozen=True)
class LeagueBaselines:
    scorecard_accuracy: float
    scorecard_consistency: float
    called_strike_bias: float
    statcast_called_strike_rate: float


@dataclass(frozen=True)
class UmpireSeasonMetrics:
    umpire_id: str
    games_observed: int
    scorecard_accuracy: float
    scorecard_consistency: float
    called_strike_bias: float
    statcast_called_strike_rate: float
    called_strike_opportunities: int


@dataclass(frozen=True)
class UmpireShadowFeatures:
    accuracy_delta: float
    consistency_delta: float
    called_strike_bias_delta: float
    statcast_called_strike_tendency: float
    games_reliability: float
    pitches_reliability: float


def shrink_to_league(
    observed: float,
    league_average: float,
    sample_size: int,
    prior_strength: float,
) -> float:
    """Empirical-Bayes-style weighted mean with a fixed league-average prior."""
    if sample_size < 0:
        raise ValueError("sample_size must be non-negative")
    if prior_strength <= 0:
        raise ValueError("prior_strength must be positive")
    weight = sample_size / (sample_size + prior_strength)
    return weight * observed + (1.0 - weight) * league_average


def build_shadow_features(
    metrics: UmpireSeasonMetrics,
    league: LeagueBaselines,
    *,
    prior_games: float = 40.0,
    prior_pitches: float = 500.0,
) -> UmpireShadowFeatures:
    """Return league-centered features; no run or strikeout effect is asserted."""
    if not metrics.umpire_id:
        raise ValueError("umpire_id must be non-empty")
    if metrics.games_observed < 0 or metrics.called_strike_opportunities < 0:
        raise ValueError("sample counts must be non-negative")
    if prior_games <= 0 or prior_pitches <= 0:
        raise ValueError("prior strengths must be positive")

    rates = (
        metrics.scorecard_accuracy,
        metrics.scorecard_consistency,
        metrics.statcast_called_strike_rate,
        league.scorecard_accuracy,
        league.scorecard_consistency,
        league.statcast_called_strike_rate,
    )
    if any(not 0.0 <= value <= 1.0 for value in rates):
        raise ValueError("accuracy, consistency, and called-strike rates must be in [0, 1]")
    if not -1.0 <= metrics.called_strike_bias <= 1.0:
        raise ValueError("called_strike_bias must be in [-1, 1]")
    if not -1.0 <= league.called_strike_bias <= 1.0:
        raise ValueError("league called_strike_bias must be in [-1, 1]")

    games = metrics.games_observed
    pitches = metrics.called_strike_opportunities
    accuracy = shrink_to_league(
        metrics.scorecard_accuracy, league.scorecard_accuracy, games, prior_games
    )
    consistency = shrink_to_league(
        metrics.scorecard_consistency, league.scorecard_consistency, games, prior_games
    )
    bias = shrink_to_league(
        metrics.called_strike_bias, league.called_strike_bias, games, prior_games
    )
    called_rate = shrink_to_league(
        metrics.statcast_called_strike_rate,
        league.statcast_called_strike_rate,
        pitches,
        prior_pitches,
    )
    return UmpireShadowFeatures(
        
