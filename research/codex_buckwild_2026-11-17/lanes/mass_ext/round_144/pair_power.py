"""Exact binomial thought experiment. No real input, I/O, network or cohort access.

One hypothetical pair A per independent game, both prices fixed at 50c/60c.
This does not implement the full R141 protocol or its eligibility gates.
"""
from math import comb, floor, sqrt
from scipy.stats import t

N = 43
Q = .10

def pair_cost(p1, p2):
    return sum(p + .07 * p * (1 - p) for p in (p1, p2))

BASE = pair_cost(.50, .60)
STRESS = pair_cost(.51, .61)

def pmf(k, probability):
    return comb(N, k) * probability**k * (1-probability)**(N-k)

def pvalue(k, cost):
    # Synthetic R143 convention: p=1 for zero variance. The preregistered
    # calculation assumes game-level t inference; this is only a sensitivity.
    if k == 0 or k == N:
        return 1.0
    mean = 1 + k/N - cost
    sd = sqrt((k * (1-k/N)**2 + (N-k) * (k/N)**2) / (N-1))
    return float(2 * t.sf(abs(mean/(sd/sqrt(N))), N-1))

def significant_if_other_p_one(k):
    # For m=2 BY, p_other=1 gives q = 3*p for the smaller p.
    return 3 * pvalue(k, BASE) <= Q

print(f'n={N} base_cost={BASE:.6f} stressed_cost={STRESS:.6f}')
print(f'positive_roi_min_narrow_wins={floor(N*(BASE-1))+1} '
      f'stressed_min_narrow_wins={floor(N*(STRESS-1))+1}')
print('assumed_narrow_probability,expected_roi,prob_positive_roi,prob_positive_stress_roi,prob_positive_by_if_other_p_one,prob_negative_by_if_other_p_one')
for probability in (.10, .15, .20, .25, .30, .40):
    weights = [pmf(k, probability) for k in range(N+1)]
    assert abs(sum(weights)-1) < 1e-12
    positive = lambda cost, k: 1+k/N > cost
    stats = [sum(weights[k] for k in range(N+1) if positive(BASE,k)),
             sum(weights[k] for k in range(N+1) if positive(STRESS,k)),
             sum(weights[k] for k in range(N+1) if positive(BASE,k) and significant_if_other_p_one(k)),
             sum(weights[k] for k in range(N+1) if not positive(BASE,k) and significant_if_other_p_one(k))]
    expected_roi = (1+probability-BASE)/BASE
    print(','.join(f'{x:.6f}' for x in (probability, expected_roi, *stats)))

positive_counts = [k for k in range(N+1) if 1+k/N > BASE and significant_if_other_p_one(k)]
negative_counts = [k for k in range(N+1) if 1+k/N < BASE and significant_if_other_p_one(k)]
print(f'positive_significant_k={positive_counts}')
print(f'negative_significant_k={negative_counts}')
