#!/usr/bin/env python3
"""Rank illustrative combo legs and quantify removal/replacement sensitivity."""

import argparse
import csv
import json
from pathlib import Path


DEFAULT_CSV = Path(__file__).with_name("lane2_weakest_leg_sensitivity.csv")
DEFAULT_JSON = Path(__file__).with_name("lane2_weakest_leg_sensitivity.json")

# Synthetic inputs only; probabilities are not observations or recommendations.
SAMPLE_LEGS = [
    {"leg": "A", "p_model": 0.86, "p_sharp": 0.85, "p_live": 0.87, "uncertainty_se": 0.02},
    {"leg": "B", "p_model": 0.82, "p_sharp": 0.83, "p_live": 0.82, "uncertainty_se": 0.05},
    {"leg": "C", "p_model": 0.80, "p_sharp": 0.79, "p_live": 0.80, "uncertainty_se": 0.04},
    {"leg": "D", "p_model": 0.78, "p_sharp": 0.80, "p_live": 0.77, "uncertainty_se": 0.06},
    {"leg": "E", "p_model": 0.72, "p_sharp": 0.78, "p_live": 0.70, "uncertainty_se": 0.08},
]

WEIGHTS = {
    "low_model_probability": 0.30,
    "low_sharp_probability": 0.25,
    "negative_model_market_gap": 0.20,
    "uncertainty": 0.15,
    "adverse_live_gap": 0.10,
}


def _clip(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def weakness_score(leg: dict[str, float | str]) -> float:
    """Return a 0..1 heuristic score; larger means more fragile."""
    p_model = float(leg["p_model"])
    p_sharp = float(leg["p_sharp"])
    uncertainty = float(leg["uncertainty_se"])
    for name, value in (("p_model", p_model), ("p_sharp", p_sharp)):
        if not 0.0 <= value <= 1.0:
            raise ValueError(f"{name} must be between 0 and 1")
    if uncertainty < 0:
        raise ValueError("uncertainty_se must be non-negative")

    terms = [
        (WEIGHTS["low_model_probability"], 1.0 - p_model),
        (WEIGHTS["low_sharp_probability"], 1.0 - p_sharp),
        (
            WEIGHTS["negative_model_market_gap"],
            _clip((p_sharp - p_model) / 0.10),
        ),
        (WEIGHTS["uncertainty"], _clip(uncertainty / 0.05)),
    ]
    if "p_live" in leg and leg["p_live"] is not None:
        p_live = float(leg["p_live"])
        if not 0.0 <= p_live <= 1.0:
            raise ValueError("p_live must be between 0 and 1")
        terms.append(
            (
                WEIGHTS["adverse_live_gap"],
                _clip((p_sharp - p_live) / 0.10),
            )
        )
    else:
        # When no valid live signal exists, omit that term and renormalize.
        weight_total = sum(weight for weight, _ in terms)
        terms = [(weight / weight_total, value) for weight, value in terms]
    return sum(weight * value for weight, value in terms)


def _product(legs: list[dict[str, float | str]], key: str) -> float:
    result = 1.0
    for leg in legs:
        result *= float(leg[key])
    return result


def build_rows() -> list[dict[str, str]]:
    ranked = sorted(SAMPLE_LEGS, key=weakness_score, reverse=True)
    weakest = ranked[0]
    remaining = [leg for leg in SAMPLE_LEGS if leg["leg"] != weakest["leg"]]
    replacement = {
        "leg": "R (hypothetical)",
        "p_model": 0.82,
        "p_sharp": 0.82,
        "p_live": 0.82,
        "uncertainty_se": 0.04,
    }
    cases = [
        ("baseline_5_legs", SAMPLE_LEGS),
        (f"remove_{weakest['leg']}_4_legs", remaining),
        (f"replace_{weakest['leg']}_with_R_5_legs", remaining + [replacement]),
    ]
    haircut_scenarios = (
        ("dec26_observed_median", 0.405),
        ("minimum_eligible", 0.60),
        ("illustrative", 0.80),
    )
    rows = []
    for case_name, legs in cases:
        p_survive = _product(legs, "p_model")
        p_sharp_product = _product(legs, "p_sharp")
        fair_multiple = 1.0 / p_survive
        for haircut_name, haircut in haircut_scenarios:
            adjusted_multiple = haircut * fair_multiple
            rows.append(
                {
                    "case": case_name,
                    "leg_count": str(len(legs)),
                    "model_survival_independence": f"{p_survive:.8f}",
                    "sharp_survival_independence": f"{p_sharp_product:.8f}",
                    "model_fair_gross_multiple": f"{fair_multiple:.8f}",
                    "haircut_scenario": haircut_name,
                    "fill_to_fair_ratio_assumed_as_payout_haircut": f"{haircut:.3f}",
                    "post_haircut_gross_multiple": f"{adjusted_multiple:.8f}",
                    "net_ev_per_unit_after_2pct_fee": f"{haircut - 1.02:.8f}",
                    "passes_60pct_fill_floor": str(haircut >= 0.60).lower(),
                    "weakest_leg_score": f"{weakness_score(weakest):.8f}",
                    "weakest_leg": str(weakest["leg"]),
                }
            )
    return rows


def write_outputs(csv_path: Path = DEFAULT_CSV, json_path: Path = DEFAULT_JSON) -> None:
    rows = build_rows()
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    summary = {
        "source": "synthetic illustrative inputs; not observed sports data",
        "weakest_leg_score_definition": (
            "weighted heuristic; see lane2_combo_multiplier_math.md"
        ),
        "weakest_leg": rows[0]["weakest_leg"],
        "weights_with_live": WEIGHTS,
        "fee_per_unit_stake": 0.02,
        "observed_dec26_wave_median_fill_to_fair": 0.405,
        "minimum_fill_to_fair_threshold": 0.60,
        "cases": [
            {
                "case": row["case"],
                "legs": int(row["leg_count"]),
                "model_survival_independence": row["model_survival_independence"],
                "sharp_survival_independence": row["sharp_survival_independence"],
                "haircut_scenario": row["haircut_scenario"],
                "post_haircut_gross_multiple": row["post_haircut_gross_multiple"],
                "net_ev_per_unit_after_2pct_fee": row["net_ev_per_unit_after_2pct_fee"],
                "passes_60pct_fill_floor": row["passes_60pct_fill_floor"] == "true",
            }
            for row in rows
        ],
    }
    json_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--json", type=Path, default=DEFAULT_JSON)
    args = parser.parse_args()
    write_outputs(args.csv, args.json)
    print(f"Wrote {args.csv} and {args.json}")


if __name__ == "__main__":
    main()
