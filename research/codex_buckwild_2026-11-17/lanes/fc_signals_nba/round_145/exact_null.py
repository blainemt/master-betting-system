#!/usr/bin/env python3
"""Exact fabricated binary-contract null, with independent dynamic-program check."""
import json
import importlib.util
import sys
from collections import Counter
from fractions import Fraction
from math import comb
from pathlib import Path

N = 20
WIN = 937
LOSS = -9063
PROB = Fraction(9063, 10000)
BY_THRESHOLD = Fraction(1, 10) / (4 * sum((Fraction(1, i) for i in range(1, 5)), Fraction()))


def flip_p_by_counts(k):
    observed = abs(k * WIN + (N - k) * LOSS)
    extreme = sum(comb(k, a) * comb(N - k, b)
                  for a in range(k + 1) for b in range(N - k + 1)
                  if abs((2*a-k)*WIN + (2*b-(N-k))*LOSS) >= observed)
    return Fraction(extreme, 2**N)


def flip_p_dynamic(k):
    # Independent recurrence over all individual sign choices, no grouped formula.
    distribution = Counter({0: 1})
    for value in [WIN] * k + [LOSS] * (N-k):
        nxt = Counter()
        for total, count in distribution.items():
            nxt[total + value] += count
            nxt[total - value] += count
        distribution = nxt
    assert sum(distribution.values()) == 2**N
    observed = abs(k*WIN + (N-k)*LOSS)
    return Fraction(sum(count for val, count in distribution.items() if abs(val) >= observed), 2**N)


def main():
    assert PROB * WIN + (1-PROB) * LOSS == 0
    probs = [Fraction(comb(N,k)) * PROB**k * (1-PROB)**(N-k) for k in range(N+1)]
    assert sum(probs, Fraction()) == 1
    flips = [flip_p_by_counts(k) for k in range(N+1)]
    assert flips == [flip_p_dynamic(k) for k in range(N+1)]
    assert flips[N] == Fraction(2, 2**N)
    out = {
        'synthetic_only': True,
        'n_independent_games': N,
        'ask': .90,
        'fee': .0063,
        'win_probability_exact_null': float(PROB),
        'mean_net_exact': '0',
        'all_wins_probability': float(probs[N]),
        'all_wins_two_sided_signflip_p': float(flips[N]),
        'nominal_threshold': .05,
        'rejection_probability_nominal': float(sum((p for p, f in zip(probs, flips) if f <= Fraction(1,20)), Fraction())),
        'nominal_rejected_win_counts': [k for k, f in enumerate(flips) if f <= Fraction(1,20)],
        'by_four_sufficient_raw_threshold': float(BY_THRESHOLD),
        'rejection_probability_sufficient_by_threshold': float(sum((p for p, f in zip(probs, flips) if f <= BY_THRESHOLD), Fraction())),
        'by_sufficient_rejected_win_counts': [k for k, f in enumerate(flips) if f <= BY_THRESHOLD],
        'monte_carlo_10000_plus_one_floor': 1/10001,
        'signflip_checks': 'grouped binomial counts equal independent per-game dynamic recurrence for all 21 win counts',
        'pvalues_by_wins': [float(p) for p in flips]
    }
    # Exercise the previous scorer using only fabricated all-win inputs.
    sys.dont_write_bytecode = True
    scorer_path = Path(__file__).resolve().parent.parent / "round_144" / "f3_scoring.py"
    spec = importlib.util.spec_from_file_location("round144_f3_scoring", scorer_path)
    scorer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scorer)
    rows = [{"game_id": str(i), "outcome": 1, "bid": .89, "ask": .90,
             "opposite_ask": .12} for i in range(N)]
    actual = scorer.score(rows)
    out["previous_scorer_synthetic_all_wins"] = {
        "follow_net_p": actual["p_values"]["follow_net"],
        "follow_net_by_q": actual["by_q_values"]["follow_net"],
        "follow_net_mean": actual["directions"]["follow"]["net_per_contract"],
    }
    assert actual["p_values"]["follow_net"] <= float(BY_THRESHOLD)
    path = Path(__file__).with_name('exact_null_results.json')
    path.write_text(json.dumps(out, indent=2) + '\n')
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    main()
