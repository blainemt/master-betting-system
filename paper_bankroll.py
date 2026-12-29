"""Pure, offline PAPER bankroll experiments. Decimal payout includes returned stake."""
import math
import random


def number(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError('Inputs must be finite numbers')
    return value


def decimal_price(ticket):
    if ticket.get('decimal_payout') is not None:
        price = number(ticket['decimal_payout'])
    else:
        american = number(ticket['american'])
        if abs(american) < 100:
            raise ValueError('American odds must have magnitude at least 100')
        price = 1 + (american / 100 if american > 0 else 100 / -american)
    if price <= 1:
        raise ValueError('Decimal payout must exceed 1')
    return price


def percentile(values, q):
    values = sorted(values)
    pos = (len(values) - 1) * q
    lo = int(pos)
    return values[lo] + (values[min(lo + 1, len(values) - 1)] - values[lo]) * (pos - lo)


def simulate(tickets, *, start=100, fraction=.05, strategy='banking', reinvest=.5,
             paths=1000, seed=17, synthetic=False, floor=1, target_multiple=2,
             stake_rule='fraction'):
    """Replay ordered outcomes or independent Bernoulli tickets (no bootstrap).

    Fraction stakes use active bankroll; supplied stakes are absolute PAPER units.
    Net winnings are split between active bankroll and an inaccessible bank.
    Ruin means active bankroll touches floor; play then stops. Drawdown and target
    use total wealth (active + bank). Replays have one deterministic path.
    """
    start, fraction, reinvest, floor = map(number, (start, fraction, reinvest, floor))
    if start <= 0 or not 0 < fraction <= 1 or not 0 <= reinvest <= 1 or not 0 <= floor < start:
        raise ValueError('Require start > floor ≥ 0, fraction in (0,1], reinvest in [0,1]')
    if strategy not in ('banking', 'partial', 'full') or stake_rule not in ('fraction', 'supplied'):
        raise ValueError('Unknown strategy or stake rule')
    if target_multiple is not None:
        target_multiple = number(target_multiple)
        if target_multiple <= 1:
            raise ValueError('Target multiple must exceed 1')
    if not 1 <= paths <= 5000 or not 1 <= len(tickets) <= 500:
        raise ValueError('Require 1–500 tickets and 1–5000 paths')
    prepared, excluded = [], 0
    for t in tickets:
        if not synthetic and t.get('hit') not in (True, False):
            excluded += 1
            continue
        price = decimal_price(t)
        p = number(t['joint_prob']) if synthetic else 0
        if synthetic and not 0 <= p <= 1:
            raise ValueError('Joint probability must be in [0,1]')
        stake = number(t['stake']) if stake_rule == 'supplied' else None
        if stake is not None and stake <= 0:
            raise ValueError('Supplied stakes must be positive')
        prepared.append((price, p, t.get('hit'), stake))
    if not prepared:
        raise ValueError('No available outcomes')
    r = {'banking': 0, 'partial': reinvest, 'full': 1}[strategy]
    rng = random.Random(seed)
    ends, drawdowns, times, banks, active_ends = [], [], [], [], []
    ruined = 0
    for _ in range(paths if synthetic else 1):
        active, bank, peak, dd, reached, ruin = start, 0, start, 0, None, False
        for i, (price, p, hit, supplied) in enumerate(prepared, 1):
            stake = min(active, supplied if supplied is not None else active * fraction)
            win = rng.random() < p if synthetic else hit
            if win:
                profit = stake * (price - 1)
                active += r * profit
                bank += (1 - r) * profit
            else:
                active -= stake
            total = active + bank
            peak = max(peak, total)
            dd = max(dd, (peak - total) / peak)
            if reached is None and target_multiple is not None and total >= start * target_multiple:
                reached = i
            if active <= floor:
                ruin = True
                break
        ends.append(active + bank)
        banks.append(bank)
        active_ends.append(active)
        drawdowns.append(dd)
        ruined += ruin
        if reached is not None:
            times.append(reached)
    def distribution(xs):
        return {f'p{q}': percentile(xs, q / 100) for q in (5, 50, 95)}
    return dict(ending=distribution(ends), drawdown=distribution(drawdowns),
                banked=distribution(banks), active=distribution(active_ends),
                ruin_probability=ruined / len(ends), target_probability=len(times) / len(ends),
                median_time_to_target=percentile(times, .5) if times else None,
                paths=len(ends), tickets=len(prepared), excluded=excluded,
                ending_samples=ends, drawdown_samples=drawdowns)
