#!/usr/bin/env python3
"""Fabricated prices only: verify frozen R136 entry algebra without data reads."""
import json
import math


def evaluate(a, b):
    m = a + b - 1
    p0 = a / (a + b)
    odds = p0 / (1 - p0)
    out = []
    for shift in (0.5 * m, -0.5 * m):
        odds_adj = odds * math.exp(shift)
        p = odds_adj / (1 + odds_adj)
        for name, q, ask in (("favorite", p, a), ("underdog", 1 - p, b)):
            fee = 0.07 * ask * (1 - ask)
            stressed = ask + 0.01
            # Strict qualification, allowing tolerance only for numerical noise.
            out.append((name, q - ask, q - ask - fee,
                        q - stressed - 0.07 * stressed * (1 - stressed)
                        if stressed <= 1 else None))
    return out


def main():
    count = selections = stressed_selections = 0
    max_pre_fee = -math.inf
    max_net = -math.inf
    for ai in range(40, 96):
        for bi in range(5, 96):
            a, b = ai / 100, bi / 100
            m = (ai + bi - 100) / 100
            if a < b or not 0 <= m <= 0.2:
                continue
            count += 1
            for _, raw, net, stress in evaluate(a, b):
                max_pre_fee = max(max_pre_fee, raw)
                max_net = max(max_net, net)
                selections += net > 1e-12
                stressed_selections += stress is not None and stress > 1e-12
                assert raw <= 1e-12
                assert net < 0
                if stress is not None:
                    assert stress < 0
    samples = {}
    for a, b in ((0.5, 0.5), (0.95, 0.05), (0.6, 0.6), (0.95, 0.25), (0.8, 0.3)):
        samples[f"{a:.2f}/{b:.2f}"] = [
            {"side": side, "forecast_minus_ask": raw, "fee_adjusted_surplus": net,
             "stressed_surplus": stress} for side, raw, net, stress in evaluate(a, b)]
    assert count > 0 and selections == 0 and stressed_selections == 0
    print(json.dumps({"inputs": "fabricated price grid only", "valid_price_pairs": count,
                      "side_forecast_combinations": 4 * count,
                      "maximum_forecast_minus_ask": max_pre_fee,
                      "maximum_fee_adjusted_surplus": max_net,
                      "qualifying_combinations": selections,
                      "stressed_qualifying_combinations": stressed_selections,
                      "examples": samples}, indent=2))

if __name__ == "__main__":
    main()
