#!/usr/bin/env python3
"""Outcome-free numerical check of the preregistered R813 screen bound."""
import json
import math


def sigmoid(x):
    if x >= 0:
        return 1 / (1 + math.exp(-x))
    e = math.exp(x)
    return e / (1 + e)


def gap(x):
    return sigmoid(x) - sigmoid(0.85 * x)


def derivative(x):
    m, p = sigmoid(x), sigmoid(0.85 * x)
    return m * (1-m) - 0.85 * p * (1-p)


# Positive maximum lies where the derivative crosses zero. Bisection; this
# numeric estimate supplements the separate global bound, it is not the proof.
lo, hi = 0.01, 20.0
assert derivative(lo) > 0 and derivative(hi) < 0
for _ in range(100):
    mid = (lo + hi) / 2
    if derivative(mid) > 0:
        lo = mid
    else:
        hi = mid
x = (lo + hi) / 2
m, p = sigmoid(x), sigmoid(0.85*x)
bound = (0.15 / 0.85) * 0.25
assert gap(x) < bound < 0.05
assert abs(gap(-x) + gap(x)) < 1e-14
assert abs(gap(0)) < 1e-15
assert abs(gap(30)) < 1e-10
# Fictional valid books, including zero-width to maximize any spread-adjusted
# edge; no real prices or settlement data are read.
for spread in (0.0, 0.02, 0.10):
    for target_m in (m, 1-m, 0.5):
        bid, ask = target_m - spread/2, target_m + spread/2
        if not 0 <= bid <= ask <= 1:
            continue
        forecast = sigmoid(0.85 * math.log(target_m/(1-target_m)))
        for chance, cost in ((forecast, ask), (1-forecast, 1-bid)):
            fee = 0.07*cost*(1-cost)
            assert chance-cost-fee < 0.05
            if cost + 0.01 < 1:
                stressed = cost + 0.01
                assert chance-stressed-0.07*stressed*(1-stressed) < 0.05
result = {"analytic_upper_bound": bound, "numerical_max_abs_gap": gap(x),
          "numerical_argmax_m": m, "numerical_p_at_argmax": p,
          "symmetric_argmax_m": 1-m, "screen_threshold": 0.05,
          "fictional_checks": "passed", "target_data_read": False}
print(json.dumps(result, indent=2, sort_keys=True))
