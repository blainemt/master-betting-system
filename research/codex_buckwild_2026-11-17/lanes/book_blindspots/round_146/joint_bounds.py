"""Paper-only binary payoff bounds; requires supplied inputs, uses no data feeds."""
import argparse
import json
import math


def evaluate(probabilities, gross_return, total_cost=1.0):
    p = list(probabilities)
    values = p + [gross_return, total_cost]
    if not p or any(not isinstance(x, (int, float)) or isinstance(x, bool)
                    or not math.isfinite(x) for x in values):
        raise ValueError('finite numeric probabilities, payout, and cost required')
    if any(x < 0 or x > 1 for x in p):
        raise ValueError('each probability must be in [0,1]')
    if gross_return <= 0 or total_cost <= 0:
        raise ValueError('gross return and total cost must be positive')
    low = max(0.0, 1.0 - math.fsum(1.0 - x for x in p))
    high = min(p)
    independent = math.prod(p)
    threshold = total_cost / gross_return
    # Equality is not positive EV. No tolerance is silently added to the gate.
    classification = ('positive for all joint distributions' if low > threshold else
                      'positive impossible from marginals' if high <= threshold else
                      'possible but not assured from marginals')
    return {'legs': len(p), 'lower_joint': low, 'upper_joint': high,
            'independent_joint_scenario': independent, 'break_even_joint': threshold,
            'independent_net_scenario': independent * gross_return - total_cost,
            'minimum_net_given_marginals': low * gross_return - total_cost,
            'maximum_net_given_marginals': high * gross_return - total_cost,
            'classification': classification}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--p', type=float, nargs='+', required=True)
    parser.add_argument('--gross-return', type=float, required=True)
    parser.add_argument('--total-cost', type=float, default=1.0)
    args = parser.parse_args()
    try:
        print(json.dumps(evaluate(args.p, args.gross_return, args.total_cost), indent=2, allow_nan=False))
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
