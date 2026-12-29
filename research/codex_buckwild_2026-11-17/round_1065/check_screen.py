#!/usr/bin/env python3
"""R816 synthetic screen feasibility; no real quotes or outcomes are read."""
import json
import math

A = 0.15
bound = math.tanh(A / 4)
best = {"YES": [-1.0, None], "NO": [-1.0, None]}
count = 0
for i in range(1, 100000):
    m = i / 100000
    p = m * math.exp(-A) / (1 - m + m * math.exp(-A))
    for half_width in (0.0, 0.01, 0.05):
        bid, ask = m - half_width, m + half_width
        if not (0 < bid <= ask < 1):
            continue
        for side, forecast, q in (("YES", p, ask), ("NO", 1-p, 1-bid)):
            margin = forecast - q - 0.07*q*(1-q)
            if margin > best[side][0]:
                best[side] = [margin, {"midpoint": m, "bid": bid, "ask": ask}]
            for stress in (0, .01):
                qstress = q + stress
                if qstress < 1:
                    assert forecast - qstress - 0.07*qstress*(1-qstress) < .05
                    count += 1
        assert abs(m-p) <= bound + 1e-14
print(json.dumps({"closed_form_max_probability_shift": bound,
                  "strictly_below_screen": bound < .05,
                  "maximum_sampled_fee_adjusted_margins": best,
                  "fictional_screen_checks_including_stress": count,
                  "evidence": "synthetic only; not real-price performance"}, indent=2))
