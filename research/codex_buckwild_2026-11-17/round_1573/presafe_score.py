"""PRESAFE scoring primitives for a future registered, unsealed look.

No file, database or network access. The caller must independently establish
cohort coverage, identity, timestamp custody, selections and seal clearance.
This module cannot verify those assertions and is not an official scorer.
"""
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING
import math
import random
from zoneinfo import ZoneInfo

FAMILIES = ('winner', 'spread', 'total')
PACIFIC = ZoneInfo('America/Los_Angeles')


def _time(s):
    t = datetime.fromisoformat(s.replace('Z', '+00:00'))
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError('timezone required')
    return t


def _p(x):
    if isinstance(x, bool):
        raise ValueError('invalid probability')
    p = float(x)
    if not math.isfinite(p) or not 0 < p < 1:
        raise ValueError('invalid probability')
    return p


def _fee(ask):
    a = Decimal(str(ask))
    return float((Decimal(100) * Decimal('0.07') * a * (1-a)).to_integral_value(rounding=ROUND_CEILING) / 100)


def _holm(pvalues):
    ordered = sorted(pvalues, key=lambda k: (pvalues[k], k))
    adjusted, previous = {}, 0.0
    for i, key in enumerate(ordered):
        previous = max(previous, min(1.0, (len(ordered)-i) * pvalues[key]))
        adjusted[key] = previous
    return adjusted


def _summary(rows):
    if not rows:
        return {'rows': 0, 'games': 0, 'scores': {}, 'calibration': {}}
    scores = {}
    for name in ('model', 'ask', 'midpoint', 'blend'):
        pp = [r[name] for r in rows]
        scores[name] = {
            'log_loss': sum(-r['y']*math.log(p)-(1-r['y'])*math.log1p(-p) for r, p in zip(rows, pp))/len(rows),
            'brier': sum((p-r['y'])**2 for r, p in zip(rows, pp))/len(rows),
        }
    bins = {}
    for lo, hi, label in ((.7, .8, '70-80'), (.8, .9, '80-90')):
        group = [r for r in rows if lo <= r['model'] < hi]
        bins[label] = {'n': len(group), 'mean_p': sum(r['model'] for r in group)/len(group) if group else None,
                       'hits': sum(r['y'] for r in group), 'hit_rate': sum(r['y'] for r in group)/len(group) if group else None}
    return {'rows': len(rows), 'games': len({r['game_id'] for r in rows}),
            'date_range': [min(r['date'] for r in rows), max(r['date'] for r in rows)],
            'scores': scores, 'calibration': bins}


def _score(rows, evidence, now):
    """Require explicit custody attestations before consuming selected rows.

    Evidence is an external assertion, not a proof. The earliest possible
    cohort completion is Dec 18 PT; other seals can require a later date.
    """
    if now.tzinfo is None or now.astimezone(PACIFIC).date().isoformat() < '2026-12-18':
        raise ValueError('forward cohort cannot yet be complete')
    required = ('all_cohort_games_settled_or_excluded', 'all_applicable_seals_released',
                'overlap_exclusions_verified', 'source_and_selection_verified', 'look_registered_before_outcomes')
    if any(evidence.get(k) is not True for k in required) or not evidence.get('registration_reference'):
        raise ValueError('missing independent gate evidence')
    if evidence.get('eligible_game_dates', 0) < 14 or evidence.get('eligible_settled_games', 0) < 200:
        raise ValueError('cohort sample gates not met')

    data, keys = [], set()
    for r in rows:
        game, family = r['game_id'], r['family']
        if not isinstance(game, str) or not game or family not in FAMILIES or (game, family) in keys:
            raise ValueError('duplicate or invalid game/family')
        keys.add((game, family))
        start, forecast, quote = (_time(r[k]) for k in ('start_utc', 'forecast_known_at', 'quote_observed_at'))
        if forecast >= start or quote >= start or start.astimezone(PACIFIC).date().isoformat() < '2026-12-04':
            raise ValueError('invalid prospective timestamps')
        model, ask, bid = (_p(r[k]) for k in ('model_probability', 'side_ask', 'side_bid'))
        if bid > ask or type(r['outcome']) is not int or r['outcome'] not in (0, 1):
            raise ValueError('crossed quote or nonbinary outcome')
        mid = (bid+ask)/2
        data.append({'game_id': game, 'family': family, 'date': start.astimezone(PACIFIC).date().isoformat(),
                     'model': model, 'ask': ask, 'midpoint': mid, 'blend': (model+mid)/2, 'y': r['outcome']})

    result = {'families': {}, 'pooled': _summary(data), 'registration_reference': evidence['registration_reference']}
    raw = {}
    rng = random.Random(20261204)
    for family in FAMILIES:
        group = [r for r in data if r['family'] == family]
        item = _summary(group)
        entries = [r for r in group if Decimal(str(r['model'])) - Decimal(str(r['ask'])) >= Decimal('0.05')]
        clusters = defaultdict(list)
        for r in entries:
            cost = r['ask'] + _fee(r['ask'])
            clusters[r['date']].append((r['y']-cost, cost))
        profit = sum(p for c in clusters.values() for p, _ in c)
        cost = sum(c for cluster in clusters.values() for _, c in cluster)
        item['paper'] = {'entries': len(entries), 'entry_dates': len(clusters), 'wins': sum(r['y'] for r in entries),
                         'profit': profit, 'cost': cost, 'roi': profit/cost if cost else None, 'holm_p': None}
        raw[family] = 1.0
        if len(clusters) >= 14:
            days = sorted(clusters)
            observed = profit/len(entries)
            draws = []
            for _ in range(10000):
                sample = [rng.choice(days) for _ in days]
                n = sum(len(clusters[d]) for d in sample)
                draws.append(sum(p for d in sample for p, _ in clusters[d])/n)
            if max(draws)-min(draws) > 1e-15:
                raw[family] = (1+sum(x-observed >= observed for x in draws))/10001
                item['paper']['holm_p'] = 0.0  # available; filled after adjustment
        result['families'][family] = item
    adjusted = _holm(raw)
    for family in FAMILIES:
        if result['families'][family]['paper']['holm_p'] is not None:
            result['families'][family]['paper']['holm_p'] = adjusted[family]
    return result


def score(rows, evidence):
    return _score(rows, evidence, datetime.now(timezone.utc))
