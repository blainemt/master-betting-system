"""Pure scoring calculations for the existing NCAAB forward plan.

This module reads no files and enforces no cohort, look, or seal gates. It is
NOT a complete scorer. The caller must establish all eligibility and register
the look before supplying any actual outcomes; see the frozen PREREG_NOTE.md.
"""
from collections import defaultdict
from decimal import Decimal, ROUND_CEILING
import math
import numpy as np

FAMILIES = ("winner", "spread", "total")


def fee(ask):
    """Dollars per contract, rounded up to a whole cent."""
    p = Decimal(str(ask))
    if not Decimal(0) < p < Decimal(1):
        raise ValueError("ask must lie strictly between zero and one")
    return float((Decimal(100) * Decimal("0.07") * p * (1-p)).to_integral_value(rounding=ROUND_CEILING) / 100)


def select_sides(rows):
    """Select one already-eligible side per (family, game), including negative edges."""
    chosen = {}
    for r in rows:
        if r['family'] not in FAMILIES or r['side'] not in ('YES', 'NO'):
            raise ValueError('invalid family or side')
        if not 0 < r['ask'] < 1 or not 0 <= r['p'] <= 1:
            raise ValueError('invalid probability')
        key = (r['family'], str(r['game_id']))
        # Ascending key: largest edge, then ticker, then YES.
        edge = Decimal(str(r['p'])) - Decimal(str(r['ask']))
        rank = (-edge, str(r['ticker']), r['side'] != 'YES')
        if key not in chosen or rank < chosen[key][0]:
            chosen[key] = (rank, r)
    return [chosen[k][1] for k in sorted(chosen)]


def probability_scores(rows):
    """Binary log loss and Brier for a complete matched set, no silent clipping."""
    if not rows:
        return None
    out = {}
    for name in ('model', 'ask', 'midpoint', 'blend'):
        ll = brier = 0.0
        for r in rows:
            p = {'model': r['p'], 'ask': r['ask'], 'midpoint': r['mid'],
                 'blend': (r['p'] + r['mid']) / 2}[name]
            y = r['y']
            if y not in (0, 1) or not 0 < p < 1:
                raise ValueError('binary outcome and interior probabilities required')
            ll -= y * math.log(p) + (1-y) * math.log1p(-p)
            brier += (p-y) ** 2
        out[name] = {'log_loss': ll/len(rows), 'brier': brier/len(rows)}
    return out


def calibration(rows):
    """Model reliability for the two prespecified half-open bands."""
    result = {}
    for lo, hi in ((0.7, 0.8), (0.8, 0.9)):
        band = [r for r in rows if lo <= r['p'] < hi]
        if any(r['y'] not in (0, 1) for r in band):
            raise ValueError('binary outcome required')
        n = len(band)
        result[f'{lo:.2f}-{hi:.2f}'] = {
            'n': n, 'mean_p': sum(r['p'] for r in band)/n if n else None,
            'hits': sum(r['y'] for r in band),
            'hit_rate': sum(r['y'] for r in band)/n if n else None,
        }
    return result


def holm(pvalues):
    """Holm step-down across all three families; unavailable tests count as 1."""
    if set(pvalues) != set(FAMILIES):
        raise ValueError('need exactly the three prespecified families')
    order = sorted(FAMILIES, key=lambda k: (1.0 if pvalues[k] is None else pvalues[k], k))
    adjusted = {}
    running = 0.0
    for i, k in enumerate(order):
        p = 1.0 if pvalues[k] is None else pvalues[k]
        if not 0 <= p <= 1:
            raise ValueError('invalid p-value')
        running = max(running, min(1.0, (len(order)-i)*p))
        adjusted[k] = None if pvalues[k] is None else running
    return adjusted


def entry_tests(selected, seed=20261204, replicates=10000):
    """Prespecified +5pp paper entries and centered Pacific-date bootstrap.

    Input rows must have eligible date_pt, y, p and ask fields. This function
    cannot establish their provenance or whether it is permissible to score.
    """
    if replicates < 1:
        raise ValueError('replicates must be positive')
    rng = np.random.default_rng(seed)
    results = {}
    raw = {}
    for family in FAMILIES:
        entries = [r for r in selected if r['family'] == family and
                   Decimal(str(r['p'])) - Decimal(str(r['ask'])) >= Decimal('0.05')]
        by_date = defaultdict(list)
        cost = profit = 0.0
        for r in entries:
            if r['y'] not in (0, 1) or not r['date_pt']:
                raise ValueError('entry needs binary grade and Pacific date')
            c = r['ask'] + fee(r['ask'])
            v = r['y'] - c
            cost += c
            profit += v
            by_date[r['date_pt']].append(v)
        result = {'entries': len(entries), 'dates': len(by_date),
                  'net_profit': profit, 'cost': cost, 'roi': profit/cost if cost else None}
        pvalue = None
        if len(by_date) >= 14:
            groups = [np.array(by_date[d], dtype=float) for d in sorted(by_date)]
            sizes = np.array([len(g) for g in groups], dtype=int)
            totals = np.array([g.sum() for g in groups])
            observed = profit / len(entries)
            indices = rng.integers(0, len(groups), size=(replicates, len(groups)))
            sampled = totals[indices].sum(axis=1) / sizes[indices].sum(axis=1)
            if not np.allclose(sampled, sampled[0], rtol=0, atol=1e-12):
                null = sampled - observed
                pvalue = (1 + int(np.count_nonzero(null >= observed))) / (replicates + 1)
        raw[family] = pvalue
        results[family] = result
    adjusted = holm(raw)
    for family in FAMILIES:
        results[family]['holm_p'] = adjusted[family]
    return results
