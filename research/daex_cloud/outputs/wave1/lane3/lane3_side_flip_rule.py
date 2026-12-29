#!/usr/bin/env python3
"""Research-only classifier for retaining an extreme-tail NO or flipping to YES."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path

from lane3_nba_ceiling_risk import (
    SYNTHETIC_PLAYERS,
    projected_mixture_mean,
    scenario_tail_probability,
)


OUTPUT_DIR = Path(__file__).resolve().parent
EXTREME_MULTIPLE = 2.5
MAX_NO_BUST_PROBABILITY = 0.02
MINIMUM_MODEL_EDGE = 0.03
YES_ALT_PRICE_RANGE = (0.80, 0.90)


@dataclass(frozen=True)
class YesAlternative:
    threshold: int
    price: float
    probability: float


@dataclass(frozen=True)
class Decision:
    action: str
    reason: str
    yes_alternative: YesAlternative | None = None


def classify_leg(
    *,
    active_rotation_scorer_or_shooter: bool,
    expected_mean: float,
    no_threshold: int,
    no_price: float,
    no_bust_probability: float,
    yes_alternatives: tuple[YesAlternative, ...] = (),
) -> Decision:
    """Classify a leg only; this function does not place or execute any wager."""
    if expected_mean <= 0:
        raise ValueError("expected_mean must be positive")
    if no_threshold < 1:
        raise ValueError("no_threshold must be at least 1")
    if not 0 <= no_price <= 1 or not 0 <= no_bust_probability <= 1:
        raise ValueError("prices and probabilities must be between 0 and 1")
    for alternative in yes_alternatives:
        if alternative.threshold < 1 or not 0 <= alternative.price <= 1:
            raise ValueError("YES alternative threshold/price is invalid")
        if not 0 <= alternative.probability <= 1:
            raise ValueError("YES alternative probability must be between 0 and 1")

    threshold_ratio = no_threshold / expected_mean
    is_extreme = threshold_ratio >= EXTREME_MULTIPLE
    no_edge = (1.0 - no_bust_probability) - no_price
    if (
        is_extreme
        and no_bust_probability <= MAX_NO_BUST_PROBABILITY
        and no_edge >= MINIMUM_MODEL_EDGE
    ):
        return Decision(
            "retain_extreme_no",
            "Extreme rung, modeled bust risk within cap, and NO model edge meets minimum.",
        )

    if active_rotation_scorer_or_shooter:
        eligible = [
            alternative
            for alternative in yes_alternatives
            if alternative.threshold < no_threshold
            and YES_ALT_PRICE_RANGE[0] <= alternative.price <= YES_ALT_PRICE_RANGE[1]
            and alternative.probability - alternative.price >= MINIMUM_MODEL_EDGE
        ]
        if eligible:
            selected = max(
                eligible,
                key=lambda item: (item.probability - item.price, -item.threshold),
            )
            return Decision(
                "flip_to_lower_yes_alt",
                "Non-qualifying NO on an active rotation scorer/shooter; selected a priced lower YES rung.",
                selected,
            )
        return Decision(
            "pass",
            "NO fails the extreme-tail gate and no lower YES alternative meets price and edge gates.",
        )

    return Decision(
        "pass",
        "NO fails the extreme-tail gate; no automatic side flip for this player classification.",
    )


def synthetic_decisions() -> list[dict[str, object]]:
    wing = SYNTHETIC_PLAYERS[0]
    wing_mean = projected_mixture_mean(
        wing["minutes"], wing["rate_per_minute"], wing["usage_multiplier"]
    )
    mid_threshold = math.ceil(1.2 * wing_mean)
    alternatives = tuple(
        YesAlternative(
            threshold,
            price,
            scenario_tail_probability(
                threshold,
                wing["minutes"],
                wing["rate_per_minute"],
                wing["usage_multiplier"],
                wing["dispersion"],
            ),
        )
        for threshold, price in ((1, 0.88), (2, 0.80), (3, 0.80))
    )
    mid_risk = scenario_tail_probability(
        mid_threshold,
        wing["minutes"],
        wing["rate_per_minute"],
        wing["usage_multiplier"],
        wing["dispersion"],
    )
    mid_decision = classify_leg(
        active_rotation_scorer_or_shooter=True,
        expected_mean=wing_mean,
        no_threshold=mid_threshold,
        no_price=0.45,
        no_bust_probability=mid_risk,
        yes_alternatives=alternatives,
    )

    extreme_threshold = math.ceil(6.0 * wing_mean)
    extreme_risk = scenario_tail_probability(
        extreme_threshold,
        wing["minutes"],
        wing["rate_per_minute"],
        wing["usage_multiplier"],
        wing["dispersion"],
    )
    extreme_decision = classify_leg(
        active_rotation_scorer_or_shooter=True,
        expected_mean=wing_mean,
        no_threshold=extreme_threshold,
        no_price=0.94,
        no_bust_probability=extreme_risk,
    )

    rows = []
    for label, threshold, risk, no_price, decision in (
        ("synthetic mid rung", mid_threshold, mid_risk, 0.45, mid_decision),
        ("synthetic extreme rung", extreme_threshold, extreme_risk, 0.94, extreme_decision),
    ):
        alt = decision.yes_alternative
        rows.append(
            {
                "case": label,
                "mean": f"{wing_mean:.4f}",
                "no_threshold": threshold,
                "threshold_to_mean": f"{threshold / wing_mean:.4f}",
                "p_no_bust": f"{risk:.6f}",
                "no_price": f"{no_price:.2f}",
                "decision": decision.action,
                "selected_yes_threshold": alt.threshold if alt else "",
                "selected_yes_probability": f"{alt.probability:.6f}" if alt else "",
                "selected_yes_price": f"{alt.price:.2f}" if alt else "",
                "reason": decision.reason,
                "illustrative": "synthetic parameters and quotes; not a forecast or recommendation",
            }
        )
    return rows


def write_synthetic_output() -> None:
    path = OUTPUT_DIR / "lane3_side_flip_demo.csv"
    rows = synthetic_decisions()
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=rows[0].keys(),
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    write_synthetic_output()
    print(f"Wrote synthetic side-flip table in {OUTPUT_DIR}")
