#!/usr/bin/env python3
"""Outcome-free screen checks on fictional, valid uncrossed binary books."""
import json
import math


def logistic(x):
    return 1.0 / (1.0 + math.exp(-x))


def shifted(m, d):
    return logistic(math.log(m / (1.0 - m)) + d)


def check(name, delta, lo, hi):
    n = 200_000
    observed = max((abs(shifted(lo + (hi-lo)*i/n, delta) - (lo + (hi-lo)*i/n)),
                    lo + (hi-lo)*i/n) for i in range(n+1))
    maximum = math.tanh(abs(delta)/4)
    m_star = logistic(-delta/2)
    assert lo <= m_star <= hi
    assert abs(abs(shifted(m_star, delta)-m_star)-maximum) < 1e-14
    assert abs(observed[0]-maximum) < 1e-10
    screens = 0
    examples = 0
    max_fee_margin = -1.0
    for m in (lo, 0.25, 0.40, 0.5, 0.55, hi, m_star):
        if not lo <= m <= hi:
            continue
        for width in (0.0, 0.02, 0.10):
            bid, ask = m-width/2, m+width/2
            if not 0 < bid <= ask < 1:
                continue
            p = shifted(m, delta)
            for side_p, q in ((p, ask), (1-p, 1-bid)):
                margin = side_p-q-0.07*q*(1-q)
                stressed_q = min(1.0, q+0.01)
                stressed = side_p-stressed_q-0.07*stressed_q*(1-stressed_q)
                assert stressed <= margin + 1e-14
                screens += (margin >= 0.05) + (stressed >= 0.05)
                max_fee_margin = max(max_fee_margin, margin)
                examples += 1
    assert screens == 0 and maximum < 0.05
    return {"study": name, "delta": delta, "midpoint_range": [lo, hi],
            "global_max_abs_shift": maximum, "attaining_midpoint": m_star,
            "grid_max_abs_shift": observed[0], "grid_at": observed[1],
            "fictional_side_examples": examples, "fictional_screens_including_stress": screens,
            "fictional_max_fee_margin": max_fee_margin}


print(json.dumps({"uses_real_prices_or_outcomes": False,
                  "results": [check("R809", -0.15, 0.15, 0.55),
                              check("R810", 0.12, 0.15, 0.85)]}, indent=2))
