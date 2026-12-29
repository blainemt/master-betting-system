"""Pure scoring math for the existing NCAAB plan; no cohort or file access.

DO NOT call on real observations until the plan's gates and all seals are met,
closed overlaps are excluded, and the look has been registered. This module
cannot verify custody, finality, sample gates, registration, or quote provenance.
The caller supplies eligible, first-forecast/last-quote side rows, including
actual binary settlement. Price-based selection is deliberately outcome-blind.
"""
from collections import defaultdict
from decimal import Decimal, ROUND_CEILING
from datetime import date
from math import isfinite, log

import numpy as np

FAMILIES = ('winner', 'spread', 'total')


def select_sides(rows):
    """Choose one largest model-minus-ask side per game and market family."""
    best = {}
    for row in rows:
        family = row['family']
        side = row['side']
        if family not in FAMILIES or side not in ('YES', 'NO'):
            raise ValueError('unknown family or side')
        p, ask, midpoint = (float(row[k]) for k in ('model', 'ask', 'midpoint'))
        if not all(isfinite(x) and 0 < x < 1 for x in (p, ask, midpoint)):
            raise ValueError('probabilities must be strictly between zero and one')
        if row['outcome'] not in (0, 1) or isinstance(row['outcome'], bool):
            raise ValueError('binary non-void settlement required')
        if not all(str(row.get(k, '')).strip() for k in ('game_id', 'ticker', 'date_pt')):
            raise ValueError('game, ticker and Pacific date required')
        try:
            date.fromisoformat(str(row['date_pt']))
        except ValueError as exc:
            raise ValueError('invalid Pacific date') from exc
        key = (family, str(row['game_id']))
        rank = (-(p - ask), str(row['ticker']), 0 if side == 'YES' else 1)
        if key in best and rank == best[key][0]:
            raise ValueError('duplicate selection key; resolve quote custody first')
        if key not in best or rank < best[key][0]:
            best[key] = (rank, row)
    return [best[key][1] for key in sorted(best)]


def fee(ask):
    """Prespecified rounded-up fee per $1 payout contract, in dollars."""
    a = Decimal(str(ask))
    return float((Decimal('100') * Decimal('0.07') * a * (1-a)).to_integral_value(rounding=ROUND_CEILING) / Decimal(100))


def holm(pvalues):
    """Holm-adjust all three tests; None contributes 1 and remains unavailable."""
    adjusted = [None] * len(pvalues)
    ranked = sorted(enumerate(1.0 if p is None else float(p) for p in pvalues), key=lambda x: x[1])
    previous = 0.0
    for rank, (index, p) in enumerate(ranked):
        if not isfinite(p) or not 0 <= p <= 1:
            raise ValueError('invalid p-value')
        previous = max(previous, min(1.0, (len(ranked) - rank) * p))
        if pvalues[index] is not None:
            adjusted[index] = previous
    return adjusted


def summarize(rows, seed=20261204, replicates=10000):
    """Compute fixed descriptive scores and three-family date-cluster ROI tests.

    Caller is responsible for all gates, independent provenance, exclusions,
    and look registration BEFORE obtaining outcome-bearing rows. The returned
    ROI is hypothetical and does not establish fills. No file or network access.
    """
    chosen = select_sides(rows)
    rng = np.random.default_rng(seed)
    output = {}
    ps = []
    for family in (*FAMILIES, 'pooled'):
        group = chosen if family == 'pooled' else [r for r in chosen if r['family'] == family]
        scores = {}
        for name in ('model', 'ask', 'midpoint', 'blend'):
            values = [((float(r['model']) + float(r['midpoint'])) / 2 if name == 'blend' else float(r[name])) for r in group]
            scores[name] = {
                'log_loss': sum(-int(r['outcome'])*log(p) - (1-int(r['outcome']))*log(1-p) for r,p in zip(group,values))/len(group) if group else None,
                'brier': sum((p-int(r['outcome']))**2 for r,p in zip(group,values))/len(group) if group else None,
            }
        bands = {}
        for lo, hi in ((.70, .80), (.80, .90)):
            band = [r for r in group if lo <= float(r['model']) < hi]
            bands[f'{lo:.2f}-{hi:.2f}'] = {'n':len(band), 'mean_p':sum(float(r['model']) for r in band)/len(band) if band else None, 'hits':sum(int(r['outcome']) for r in band), 'hit_rate':sum(int(r['outcome']) for r in band)/len(band) if band else None}
        entries = [r for r in group if Decimal(str(r['model'])) - Decimal(str(r['ask'])) >= Decimal('0.05')]
        clustered = defaultdict(list)
        cost = 0.0
        for r in entries:
            c = float(r['ask']) + fee(r['ask'])
            cost += c
            clustered[str(r['date_pt'])].append(int(r['outcome']) - c)
        net = sum(sum(v) for v in clustered.values())
        pvalue = None
        if family != 'pooled' and len(clustered) >= 14:
            days = sorted(clustered)
            totals = np.array([sum(clustered[d]) for d in days])
            counts = np.array([len(clustered[d]) for d in days])
            mean = net / len(entries)
            centered = totals - mean * counts
            if np.any(np.abs(centered) > 1e-12):
                draws = rng.integers(0, len(days), size=(replicates, len(days)))
                bootstrap = centered[draws].sum(axis=1) / counts[draws].sum(axis=1)
                pvalue = (1 + int(np.count_nonzero(bootstrap >= mean))) / (replicates + 1)
        if family != 'pooled':
            ps.append(pvalue)
        output[family] = {'n':len(group), 'games':len({str(r['game_id']) for r in group}), 'date_range':[min(str(r['date_pt']) for r in group), max(str(r['date_pt']) for r in group)] if group else None, 'scores':scores, 'bands':bands, 'entries':len(entries), 'entry_dates':len(clustered), 'entry_cost':cost, 'entry_net':net, 'roi':net/cost if cost else None}
    for family, adjusted in zip(FAMILIES, holm(ps)):
        output[family]['roi_holm_p'] = adjusted
    return output
