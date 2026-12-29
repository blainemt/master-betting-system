#!/usr/bin/env python3
"""Pregame arithmetic only; reads the frozen R140 cohort, never outcomes."""
import hashlib
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
cohort_path = HERE.parent / 'round_140' / 'cohort.json'
raw = cohort_path.read_bytes()
cohort = json.loads(raw)

def fee(a):
    return 0.07 * a * (1 - a)

def edge(q, a):
    cost = a + fee(a)
    return {'ask': a, 'fee': fee(a), 'hurdle': cost,
            'expected_profit': q - cost, 'expected_roi': (q - cost) / cost}

def stressed(q, a):
    a = round(a + .01, 10)
    return None if a >= 1 else edge(q, a)

rows = []
for row in cohort['rows']:
    market = row['market']
    ay, an = market['yes_ask'], market['no_ask']
    midpoint = (ay + 1 - an) / 2
    assert abs(midpoint-row['midpoint']) < 1e-12
    assert abs(row['forecast_plus'] - (midpoint + .03)) < 1e-12
    assert abs(row['forecast_minus'] - (midpoint - .03)) < 1e-12
    combined = 1 - ay - an - fee(ay) - fee(an)
    stressed_combined = (1 - (ay+.01) - (an+.01) - fee(ay+.01) - fee(an+.01)) if max(ay, an)+.01 < 1 else None
    scenarios=[]
    for sign in ('minus','plus'):
        q=row['forecast_'+sign]
        yes=edge(q, ay); no=edge(1-q, an)
        assert abs(yes['expected_profit'] + no['expected_profit'] - combined) < 1e-12
        scenarios.append({'scenario':sign, 'q_yes':q, 'yes':yes, 'no':no,
                          'yes_stress':stressed(q,ay), 'no_stress':stressed(1-q,an)})
    rows.append({'game_id':row['game_id'], 'ticker':market['ticker'], 'flags':row['flags'],
                 'midpoint':midpoint, 'combined_profit':combined,
                 'combined_stress_profit':stressed_combined, 'scenarios':scenarios})

directions = [x[k] for row in rows for x in row['scenarios'] for k in ('yes','no')]
stress = [x[k] for row in rows for x in row['scenarios'] for k in ('yes_stress','no_stress')]
summary = {'games':len(rows), 'scenario_side_pairs':len(directions),
           'strictly_positive_expected_profit':sum(x['expected_profit'] > 1e-12 for x in directions),
           'stress_tradeable':sum(x is not None for x in stress),
           'stress_positive':sum(x is not None and x['expected_profit'] > 1e-12 for x in stress),
           'combined_cost_profit_min':min(x['combined_profit'] for x in rows),
           'combined_cost_profit_max':max(x['combined_profit'] for x in rows),
           'combined_stress_profit_min':min(x['combined_stress_profit'] for x in rows),
           'combined_stress_profit_max':max(x['combined_stress_profit'] for x in rows),
           'feature_counts':dict(Counter(k for row in rows for k,v in row['flags'].items() if v))}
result = {'scope':'R140 frozen pregame scenarios; no outcomes, execution, or new hypothesis tests',
          'cohort_sha256':hashlib.sha256(raw).hexdigest(), 'code_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          'summary':summary, 'rows':rows}
print(json.dumps(result,indent=2,sort_keys=True))
