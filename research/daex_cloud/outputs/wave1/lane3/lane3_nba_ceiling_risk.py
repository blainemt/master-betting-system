#!/usr/bin/env python3
"""Synthetic NBA rebound/assist right-tail model; no real player data is read."""

from __future__ import annotations

import csv
import itertools
import math
from dataclasses import dataclass
from pathlib import Path


OUTPUT_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Shock:
    name: str
    probability: float
    minutes_multiplier: float = 1.0
    minutes_add: float = 0.0
    usage_multiplier: float = 1.0


# Deliberately illustrative priors; fit/validate these from historical data before use.
DEFAULT_SHOCKS = (
    Shock("minutes_spike", 0.06, minutes_multiplier=1.20),
    Shock("overtime", 0.08, minutes_add=3.5),
    Shock("teammate_absence", 0.10, minutes_multiplier=1.12, usage_multiplier=1.08),
    Shock("blowout", 0.16, minutes_multiplier=0.84),
    Shock("foul_trouble", 0.12, minutes_multiplier=0.80),
)


def negative_binomial_tail(threshold: int, mean: float, dispersion: float) -> float:
    """Return P(Y >= threshold) for NB2, with Var(Y)=mean+dispersion*mean**2."""
    if threshold < 0:
        raise ValueError("threshold must be nonnegative")
    if mean < 0 or dispersion <= 0:
        raise ValueError("mean must be nonnegative and dispersion must be positive")
    if threshold == 0:
        return 1.0
    if mean == 0:
        return 0.0

    shape = 1.0 / dispersion
    success_probability = shape / (shape + mean)
    log_probability = (
        math.lgamma(threshold + shape)
        - math.lgamma(shape)
        - math.lgamma(threshold + 1)
        + shape * math.log(success_probability)
        + threshold * math.log1p(-success_probability)
    )
    probability = math.exp(log_probability) if log_probability > -746 else 0.0
    tail = probability
    count = threshold
    while probability > 0.0 and count < threshold + 100_000:
        probability *= ((count + shape) / (count + 1)) * (1 - success_probability)
        count += 1
        tail += probability
        if probability <= tail * 1e-14 and count > mean:
            break
    return min(1.0, max(0.0, tail))


def scenario_tail_probability(
    threshold: int,
    expected_minutes: float,
    rate_per_minute: float,
    usage_multiplier: float,
    dispersion: float,
    shocks: tuple[Shock, ...] = DEFAULT_SHOCKS,
    opportunity_multiplier: float = 1.0,
) -> float:
    """Average NB tails over independent, discrete game/role shocks."""
    if expected_minutes < 0 or rate_per_minute < 0:
        raise ValueError("minutes and rate_per_minute must be nonnegative")
    if usage_multiplier < 0 or opportunity_multiplier < 0:
        raise ValueError("usage and opportunity multipliers must be nonnegative")
    tail = 0.0
    for active in itertools.product((False, True), repeat=len(shocks)):
        weight = 1.0
        minutes_multiplier = 1.0
        minutes_add = 0.0
        usage = usage_multiplier
        for shock, is_active in zip(shocks, active):
            if is_active:
                weight *= shock.probability
                minutes_multiplier *= shock.minutes_multiplier
                minutes_add += shock.minutes_add
                usage *= shock.usage_multiplier
            else:
                weight *= 1.0 - shock.probability
        minutes = expected_minutes * minutes_multiplier + minutes_add
        conditional_mean = minutes * rate_per_minute * usage * opportunity_multiplier
        tail += weight * negative_binomial_tail(threshold, conditional_mean, dispersion)
    return tail


def projected_mixture_mean(
    expected_minutes: float,
    rate_per_minute: float,
    usage_multiplier: float,
    shocks: tuple[Shock, ...] = DEFAULT_SHOCKS,
    opportunity_multiplier: float = 1.0,
) -> float:
    """Return the probability-weighted mean across the same shock scenarios."""
    mean = 0.0
    for active in itertools.product((False, True), repeat=len(shocks)):
        weight = 1.0
        minutes_multiplier = 1.0
        minutes_add = 0.0
        usage = usage_multiplier
        for shock, is_active in zip(shocks, active):
            if is_active:
                weight *= shock.probability
                minutes_multiplier *= shock.minutes_multiplier
                minutes_add += shock.minutes_add
                usage *= shock.usage_multiplier
            else:
                weight *= 1.0 - shock.probability
        minutes = expected_minutes * minutes_multiplier + minutes_add
        mean += weight * minutes * rate_per_minute * usage * opportunity_multiplier
    return mean


SYNTHETIC_PLAYERS = (
    {
        "player": "Synthetic wing",
        "stat": "rebounds",
        "minutes": 30.0,
        "rate_per_minute": 0.22,
        "usage_multiplier": 0.95,
        "opportunity_multiplier": 1.0,
        "dispersion": 0.55,
    },
    {
        "player": "Synthetic guard",
        "stat": "assists",
        "minutes": 34.0,
        "rate_per_minute": 0.16,
        "usage_multiplier": 1.15,
        "opportunity_multiplier": 1.0,
        "dispersion": 0.45,
    },
    {
        "player": "Synthetic reserve",
        "stat": "rebounds",
        "minutes": 20.0,
        "rate_per_minute": 0.12,
        "usage_multiplier": 1.0,
        "opportunity_multiplier": 1.0,
        "dispersion": 0.55,
    },
    {
        "player": "Synthetic big",
        "stat": "assists",
        "minutes": 29.0,
        "rate_per_minute": 0.30,
        "usage_multiplier": 0.90,
        "opportunity_multiplier": 1.0,
        "dispersion": 0.45,
    },
)


def write_synthetic_outputs() -> None:
    tail_path = OUTPUT_DIR / "lane3_nba_tail_demo.csv"
    with tail_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=(
                "player",
                "stat",
                "mean",
                "threshold",
                "threshold_to_mean",
                "p_at_or_above",
                "illustrative",
            ),
            lineterminator="\n",
        )
        writer.writeheader()
        for player in SYNTHETIC_PLAYERS:
            mean = projected_mixture_mean(
                player["minutes"],
                player["rate_per_minute"],
                player["usage_multiplier"],
                opportunity_multiplier=player["opportunity_multiplier"],
            )
            for ratio in (1.0, 1.5, 2.5):
                threshold = max(1, math.ceil(mean * ratio))
                probability = scenario_tail_probability(
                    threshold,
                    player["minutes"],
                    player["rate_per_minute"],
                    player["usage_multiplier"],
                    player["dispersion"],
                    opportunity_multiplier=player["opportunity_multiplier"],
                )
                writer.writerow(
                    {
                        "player": player["player"],
                        "stat": player["stat"],
                        "mean": f"{mean:.4f}",
                        "threshold": threshold,
                        "threshold_to_mean": f"{threshold / mean:.4f}",
                        "p_at_or_above": f"{probability:.6f}",
                        "illustrative": "synthetic parameters; not a forecast",
                    }
                )

    shock_path = OUTPUT_DIR / "lane3_nba_shock_sensitivity.csv"
    with shock_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=(
                "player",
                "stat",
                "threshold",
                "scenario",
                "scenario_probability",
                "conditional_p_at_or_above",
                "baseline_p_at_or_above",
                "change_vs_baseline",
                "illustrative",
            ),
            lineterminator="\n",
        )
        writer.writeheader()
        for player in SYNTHETIC_PLAYERS:
            mean = projected_mixture_mean(
                player["minutes"],
                player["rate_per_minute"],
                player["usage_multiplier"],
                opportunity_multiplier=player["opportunity_multiplier"],
            )
            threshold = max(1, math.ceil(mean * 1.5))
            baseline = scenario_tail_probability(
                threshold,
                player["minutes"],
                player["rate_per_minute"],
                player["usage_multiplier"],
                player["dispersion"],
                shocks=(),
                opportunity_multiplier=player["opportunity_multiplier"],
            )
            for shock in DEFAULT_SHOCKS:
                conditional = scenario_tail_probability(
                    threshold,
                    player["minutes"],
                    player["rate_per_minute"],
                    player["usage_multiplier"],
                    player["dispersion"],
                    shocks=(
                        Shock(
                            shock.name,
                            1.0,
                            shock.minutes_multiplier,
                            shock.minutes_add,
                            shock.usage_multiplier,
                        ),
                    ),
                    opportunity_multiplier=player["opportunity_multiplier"],
                )
                writer.writerow(
                    {
                        "player": player["player"],
                        "stat": player["stat"],
                        "threshold": threshold,
                        "scenario": shock.name,
                        "scenario_probability": f"{shock.probability:.4f}",
                        "conditional_p_at_or_above": f"{conditional:.6f}",
                        "baseline_p_at_or_above": f"{baseline:.6f}",
                        "change_vs_baseline": f"{conditional - baseline:+.6f}",
                        "illustrative": "shock held active; probabilities are assumed",
                    }
                )


if __name__ == "__main__":
    write_synthetic_outputs()
    print(f"Wrote synthetic tail and shock tables in {OUTPUT_DIR}")
