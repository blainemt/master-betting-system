#!/usr/bin/env python3
"""Generate illustrative combo-insurance sensitivity data using stdlib only."""

import argparse
import csv
import math
from pathlib import Path


DEFAULT_OUTPUT = Path(__file__).with_name("lane2_combo_insurance_sensitivity.csv")


def _beta_moment(power: int, alpha: float, beta: float) -> float:
    """Return E[X**power] for X ~ Beta(alpha, beta), for integer power >= 0."""
    if power < 0:
        raise ValueError("power must be non-negative")
    result = 1.0
    for i in range(power):
        result *= (alpha + i) / (alpha + beta + i)
    return result


def combo_probabilities(
    n: int,
    p: float,
    protected: int,
    rho: float = 0.0,
    correlated_legs: int = 0,
    correlated_protected: int = 0,
) -> tuple[float, float]:
    """Return (all-leg probability, insured survival probability).

    Insurance pays when all unprotected legs win and at most one protected
    leg loses. A beta-binomial shared success-rate factor creates exchangeable
    positive correlation within the specified correlated group.
    """
    if n < 1 or not 0 <= protected <= n:
        raise ValueError("require n >= 1 and 0 <= protected <= n")
    if not 0.0 < p < 1.0:
        raise ValueError("p must be strictly between 0 and 1")
    if not 0.0 <= rho < 1.0:
        raise ValueError("rho must satisfy 0 <= rho < 1")
    if not 0 <= correlated_legs <= n:
        raise ValueError("correlated_legs must be between 0 and n")
    if not 0 <= correlated_protected <= min(protected, correlated_legs):
        raise ValueError("invalid correlated_protected count")
    if protected - correlated_protected > n - correlated_legs:
        raise ValueError("too many protected legs outside the correlated group")

    g = correlated_legs if rho > 0 else 0
    if g == 0:
        p_all = p**n
        one_protected_miss = protected * (p ** (n - 1)) * (1.0 - p)
    else:
        concentration = (1.0 / rho) - 1.0
        alpha = p * concentration
        beta = (1.0 - p) * concentration
        group_all = _beta_moment(g, alpha, beta)
        p_all = group_all * (p ** (n - g))
        group_one_miss = (
            _beta_moment(g - 1, alpha, beta) - group_all
        ) * (p ** (n - g))
        outside_protected = protected - correlated_protected
        outside_one_miss = 0.0
        if outside_protected:
            outside_one_miss = (
                outside_protected
                * group_all
                * (p ** (n - g - 1))
                * (1.0 - p)
            )
        one_protected_miss = (
            correlated_protected * group_one_miss + outside_one_miss
        )

    return p_all, min(1.0, p_all + one_protected_miss)


def build_rows() -> list[dict[str, float | int | str]]:
    fee = 0.02
    rows = []
    for n in range(2, 11):
        group_size = min(n, 4)
        for p in (0.75, 0.80, 0.85, 0.90):
            for rho in (0.0, 0.10):
                for protected in range(min(3, n) + 1):
                    # For rho > 0, assume all protected legs are in the
                    # correlated same-game group.
                    correlated_protected = protected if rho > 0 else 0
                    p_all, p_insured = combo_probabilities(
                        n=n,
                        p=p,
                        protected=protected,
                        rho=rho,
                        correlated_legs=group_size if rho > 0 else 0,
                        correlated_protected=correlated_protected,
                    )
                    all_fair_gross = 1.0 / p_all
                    insured_fair_gross = 1.0 / p_insured
                    expected_return_insured_at_all_fair = (
                        all_fair_gross * p_insured
                    )
                    rows.append(
                        {
                            "n_legs": n,
                            "leg_probability": f"{p:.2f}",
                            "protected_legs": protected,
                            "rho_within_group": f"{rho:.2f}",
                            "correlated_group_legs": group_size if rho > 0 else 0,
                            "protected_in_group": correlated_protected,
                            "p_all_correct": f"{p_all:.10f}",
                            "p_insured_survival": f"{p_insured:.10f}",
                            "survival_probability_delta": f"{p_insured - p_all:.10f}",
                            "all_correct_fair_gross_multiple": f"{all_fair_gross:.8f}",
                            "expected_gross_return_at_all_correct_fair_quote": (
                                f"{expected_return_insured_at_all_fair:.8f}"
                            ),
                            "expected_payout_multiple_delta": (
                                f"{expected_return_insured_at_all_fair - 1.0:.8f}"
                            ),
                            "net_ev_at_all_correct_fair_quote_fee_2pct": (
                                f"{expected_return_insured_at_all_fair - 1.02:.8f}"
                            ),
                            "insured_fair_gross_multiple": f"{insured_fair_gross:.8f}",
                            "net_ev_at_insured_fair_quote_fee_2pct": "-0.02000000",
                        }
                    )
    return rows


def write_csv(output: Path = DEFAULT_OUTPUT) -> None:
    rows = build_rows()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    write_csv(args.output)
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
