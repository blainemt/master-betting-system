#!/usr/bin/env python3
"""Fabricated examples only; reads no files, sources, prices, or outcomes."""
import json
import math
from statistics import NormalDist


def clustered_se(groups):
    """K1's cluster-robust SE for a row-weighted mean, G/(G-1)."""
    n = sum(len(g) for g in groups)
    count = len(groups)
    if count < 2 or not n or any(not g for g in groups):
        raise ValueError("need at least two nonempty clusters")
    mean = sum(map(sum, groups)) / n
    return mean, math.sqrt(sum((sum(g) - mean * len(g)) ** 2 for g in groups)
                           * count / (count - 1)) / n


def analytic_fee(price):
    if not 0 <= price <= 1:
        raise ValueError("price outside [0,1]")
    return .07 * price * (1 - price)


def rounded_proxy_fee(price):
    return math.ceil(analytic_fee(price) * 100 - 1e-9) / 100


def main():
    groups = [[.1], [.2], [.3], [.4]]
    mean, se = clustered_se(groups)
    _, duplicated_se = clustered_se([x * 2 for x in groups])
    assert math.isclose(mean, .25, abs_tol=1e-14)
    assert math.isclose(se, math.sqrt(1 / 240), rel_tol=1e-14)
    assert math.isclose(se, duplicated_se, rel_tol=1e-14)
    p, stress = .5, .51
    z90 = NormalDist().inv_cdf(.9)
    assert math.isclose(analytic_fee(p), .0175, abs_tol=1e-14)
    assert math.isclose(rounded_proxy_fee(p), .02, abs_tol=1e-14)
    assert math.isclose(stress + analytic_fee(stress) - p - analytic_fee(p), .009993, abs_tol=1e-14)
    results = {
        'data': 'fabricated examples only', 'clusters': len(groups),
        'synthetic_mean': mean, 'clustered_se': se,
        'duplicated_rows_same_cluster_se': duplicated_se,
        'one_sided_normal_90pct_z': z90,
        'k1_script_multiplier': 1.645,
        'k1_multiplier_one_sided_coverage': NormalDist().cdf(1.645),
        'synthetic_lcb_one_sided_90pct': mean-z90*se,
        'synthetic_lcb_k1_multiplier': mean-1.645*se,
        'ask': p, 'analytic_fee': analytic_fee(p),
        'ceil_fee_proxy': rounded_proxy_fee(p), 'stressed_ask': stress,
        'stressed_analytic_fee': analytic_fee(stress),
        'stressed_ceil_fee_proxy': rounded_proxy_fee(stress),
        'analytic_cost_increase': stress+analytic_fee(stress)-p-analytic_fee(p),
    }
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
