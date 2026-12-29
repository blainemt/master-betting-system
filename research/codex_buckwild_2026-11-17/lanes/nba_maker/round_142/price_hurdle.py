#!/usr/bin/env python3
"""Outcome-blind descriptive price hurdles for the immutable R140 archive."""
import collections
import datetime as dt
from decimal import Decimal as D
import hashlib
import json
from pathlib import Path
import statistics
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
SOURCE = 'research/codex_buckwild_2026-11-17/lanes/nba_maker/round_140/cohort.json'
COMMIT = '4fef552480df943c546f12926a129c6ce378fae3'
SIDES = ('yes', 'no')
RULES = ('mid', 'mid-1', 'mid-2', 'bid+1')
DEPTHS = ('small', 'large')


def calc(bid, ask, paper):
    if any(type(n) is not int for n in (bid, ask, paper)):
        raise ValueError('prices must be integer cents')
    mid = D(bid + ask) / 2
    if not (1 <= bid < ask <= 99 and 1 <= paper < ask and paper <= mid):
        raise ValueError('invalid initial book or intention')
    p = D(paper) / 100
    hurdle = p + D('.07') * p * (1 - p)
    headroom = D(ask) / 100 - hurdle
    stress_cents = paper + 1
    eligible = 1 <= stress_cents < ask and stress_cents <= mid
    ps = D(stress_cents) / 100
    stress_hurdle = ps + D('.07') * ps * (1 - ps) if eligible else None
    return hurdle, headroom, stress_hurdle


def describe(xs):
    if not xs:
        return None
    return {'min': float(min(xs)), 'mean': float(statistics.mean(xs)), 'max': float(max(xs))}


def analyze(rows):
    cells = collections.defaultdict(list)
    price_keys = set()
    label_keys = set()
    for x in rows:
        side, rule, depth = x['side'], x['rule'], x['depth_bucket']
        if side not in SIDES or rule not in RULES or depth not in DEPTHS:
            raise ValueError('unknown cell')
        if not x['game'] or not x['ticker']:
            raise ValueError('missing identity')
        size = D(str(x['own_size']))
        if not size.is_finite() or size <= 0 or depth != ('small' if size < 100 else 'large'):
            raise ValueError('invalid depth')
        bid, ask, p = x['bid_cents'], x['ask_cents'], x['paper_bid_cents']
        h, gap, stress = calc(bid, ask, p)
        mid_floor = (bid + ask) // 2
        expected = {'mid': mid_floor, 'mid-1': mid_floor-1, 'mid-2': mid_floor-2, 'bid+1': bid+1}[rule]
        if p != expected or D(str(x['mid_cents'])) != D(bid + ask)/2:
            raise ValueError('rule or midpoint mismatch')
        label = (x['ticker'], side, rule)
        if label in label_keys:
            raise ValueError('duplicate intention label')
        label_keys.add(label)
        price_keys.add((x['ticker'], side, p))
        cells[(side, rule, depth)].append((x['game'], h, gap, stress, ask))
    out = []
    for side in SIDES:
        for rule in RULES:
            for depth in DEPTHS:
                part = cells[(side, rule, depth)]
                out.append({'side': side, 'rule': rule, 'depth': depth,
                    'intentions': len(part), 'games': len({r[0] for r in part}),
                    'fee_stress_hurdle': describe([r[1] for r in part]),
                    'ask_minus_hurdle': describe([r[2] for r in part]),
                    'plus1_eligible': sum(r[3] is not None for r in part),
                    'plus1_fee_stress_hurdle': describe([r[3] for r in part if r[3] is not None]),
                    'plus1_ask_minus_hurdle': describe([D(r[4])/100-r[3] for r in part if r[3] is not None])})
    return {'intentions': len(rows), 'distinct_game_ids': len({x['game'] for x in rows}),
            'distinct_ticker_side_price': len(price_keys),
            'repeated_same_price_labels': len(rows)-len(price_keys), 'cells': out}


def main():
    disk = (ROOT / SOURCE).read_bytes()
    committed = subprocess.check_output(['git', 'show', f'{COMMIT}:{SOURCE}'], cwd=ROOT)
    sha = hashlib.sha256(disk).hexdigest()
    if sha != hashlib.sha256(committed).hexdigest():
        raise SystemExit('archive differs from committed bytes')
    obj = json.loads(disk)
    result = analyze(obj['intentions'])
    if result['intentions'] != 512:
        raise SystemExit('unexpected fixed cohort size')
    result.update({'source_sha256': sha, 'source_commit': COMMIT,
      'description': 'Previously exposed college pregame price arithmetic, not EV or execution',
      'economic_tests': 0, 'outcomes_accessed': False,
      'calendar_max_dates': {
        'r139_discovery': (dt.date(2026,12,1)-dt.date(2026,12,1)).days+1,
        'r139_validation': (dt.date(2026,12,7)-dt.date(2026,12,2)).days+1,
        'r140_discovery': (dt.date(2026,12,7)-dt.date(2026,12,1)).days+1,
        'r140_validation': (dt.date(2026,12,21)-dt.date(2026,12,15)).days+1}})
    (HERE/'results.json').write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+'\n')
    print(json.dumps(result, indent=2, sort_keys=True))

if __name__ == '__main__':
    main()
