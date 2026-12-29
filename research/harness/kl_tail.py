"""Research-only fixed-cohort support with two prepaid block bounds.

Independent blocks, fixed outcome-blind design; arbitrary dependence within
blocks. This is neither an anytime bound nor an operational certificate.
"""
import math

from research.harness.finite_sample import tail_support


NUMERICAL_GUARD = 1e-12


def bernoulli_kl(x, q):
    """Binary relative entropy D(x || q), including boundary values."""
    if (isinstance(x, bool) or isinstance(q, bool) or
            not isinstance(x, (int, float)) or not isinstance(q, (int, float)) or
            not math.isfinite(x) or not math.isfinite(q) or
            not 0 <= x <= 1 or not 0 <= q <= 1):
        raise ValueError('KL arguments must be finite probabilities')
    if x == q:
        return 0.
    if q in (0, 1):
        return math.inf
    if x == 0:
        return -math.log1p(-q)
    if x == 1:
        return -math.log(q)
    return max(0., math.fsum((x * math.log(x/q),
                             (1-x) * (math.log1p(-x)-math.log1p(-q)))))


def kl_lower(hit, log_budget, max_weight):
    """Invert D(hit || lower) = max_weight * log_budget downwards."""
    if (not 0 <= hit <= 1 or not math.isfinite(hit) or
            not math.isfinite(log_budget) or log_budget <= 0 or
            not math.isfinite(max_weight) or not 0 < max_weight <= 1):
        raise ValueError('Invalid concentration inputs')
    if hit == 0:
        return 0.
    cost = math.nextafter(max_weight * log_budget, math.inf)
    if hit == 1:
        return max(0., math.exp(-cost)-NUMERICAL_GUARD)
    lo, hi = 0., hit
    for _ in range(100):
        mid = (lo+hi)/2
        if mid == lo or mid == hi:
            break
        if bernoulli_kl(hit, mid) >= cost:
            lo = mid
        else:
            hi = mid
    return max(0., lo-NUMERICAL_GUARD)


def hybrid_tail_support(rows, *, alpha=.05, comparisons=1, tolerance=.02,
                        min_games=200):
    """Maximum of Hoeffding and weighted-KL lower bounds, paying for both.

    K comparisons consumes 2*K component checks, including empty/incomplete
    cells. Never take the maximum of two bounds each using the full budget.
    The KL effective block count is 1/max(weight), NOT 1/sum(weight**2).
    All validation and full selected-state accounting follow round 38.
    """
    if type(comparisons) is not int or comparisons < 1:
        raise ValueError('comparisons must be a positive integer')
    answer = tail_support(rows, alpha=alpha, comparisons=2*comparisons,
                          tolerance=tolerance, min_games=min_games)
    n = answer['selected_n']
    maximum = max(answer['block_sizes'].values())/n if n else None
    hit = answer['full_cohort_hit_rate']
    hoeffding = answer['conditional_expected_hit_lower']
    if hoeffding is not None:
        hoeffding = max(0., hoeffding-NUMERICAL_GUARD)
    kl = kl_lower(hit, math.log(2*comparisons)-math.log(alpha), maximum) if hit is not None else None
    lower = max(hoeffding, kl) if hit is not None else None
    supported = bool(lower is not None and n >= min_games and
                     lower >= answer['mean_p']-tolerance)
    reasons = [r for r in answer['reasons'] if r != 'block_bound_below_claim_minus_tolerance']
    if lower is not None and lower < answer['mean_p']-tolerance:
        reasons.append('block_bound_below_claim_minus_tolerance')
    answer.update(method='prepaid_hoeffding_kl_hybrid', comparisons=comparisons,
        component_comparisons=2*comparisons, max_block_weight=maximum,
        kl_effective_blocks=1/maximum if maximum is not None else None,
        hoeffding_lower=hoeffding, kl_lower=kl,
        conditional_expected_hit_lower=lower,
        conditional_expected_gap_lower=lower-answer['mean_p'] if lower is not None else None,
        numerical_support_gate=supported, reasons=reasons,
        numerical_downward_guard=NUMERICAL_GUARD)
    return answer
