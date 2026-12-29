#!/usr/bin/env python3
"""Independent scalar reconstruction of fixed bucket point estimates."""
from collections import defaultdict
import csv, gzip, json, math
from pathlib import Path

D = Path(__file__).resolve().parent
old = json.loads((D.parent/'round_133/results.json').read_text())
reported = json.loads((D/'results.json').read_text())
model = next(v for v in old['comparisons'] if v['feature'] == 'concentration')
names = model['features']
stats = defaultdict(lambda: [0, 0., 0.])
with gzip.open(D.parent/'round_126/features.csv.gz', 'rt', newline='') as stream:
    for row in csv.DictReader(stream):
        if row['season'] not in ('2024-25', '2025-26'):
            continue
        z = model['coefficients'][0] + sum(
            b*(float(row[k])-m)/s for k, m, s, b in
            zip(names, model['means'], model['sd'], model['coefficients'][1:]))
        prob = min(.999, max(.001, 1/(1+math.exp(-z))))
        for i, (lo, hi) in enumerate(((.75, .85), (.85, .95))):
            if lo <= prob < hi:
                for period in (row['season'], 'pooled'):
                    x = stats[(i, period)]
                    x[0] += 1
                    x[1] += float(row['appear'])
                    x[2] += prob
checks = 0
for i, result in enumerate(reported['buckets']):
    for period, r in result['periods'].items():
        n, obs, pred = stats[(i, period)]
        assert n == r['n']
        assert abs(obs/n-r['observed']) < 1e-12
        assert abs(pred/n-r['forecast']) < 1e-12
        assert abs((obs-pred)/n-r['residual']) < 1e-12
        checks += 1
(D/'verification.json').write_text(json.dumps({'period_checks': checks, 'status': 'passed',
    'scope': 'scalar point estimates only; not bootstrap, p values, fitting, source provenance or timing'}, indent=2)+'\n')
print('Six scalar point-estimate checks passed.')
