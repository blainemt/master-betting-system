"""CLA-535 S5: NFL game no-huddle index terciles vs total residual and tail rates, with a by-half (date) stability split.
Reuses nfl_tempo_games.jsonl and data/raw/nfl_games.csv. As-of features use strictly earlier games."""
import json, csv, collections, datetime
import numpy as np

S = '/workspace/master-betting/research/claude_architect/reports/CLA-535_scripts/'
G = [json.loads(l) for l in open(S + 'nfl_tempo_games.jsonl')]
lines = {}
for row in csv.DictReader(open('/workspace/master-betting/data/raw/nfl_games.csv')):
    if row['season'] == '2026' and row['total_line']:
        lines[(row['home_team'], row['away_team'], row['week'])] = float(row['total_line'])
hist = collections.defaultdict(list); rows = []
for g in G:
    fe = {}
    for t in g['T']:
        h = hist[t]
        if len(h) >= 2:
            fe[t] = sum(x['nohuddle_txt'] for x in h) / sum(x['snaps'] for x in h)
    tot = lines.get((g['home'], g['away'], str(g['week'])))
    if len(fe) == 2 and tot is not None:
        pts = sum(v['pts'] for v in g['T'].values())
        rows.append({'d': g['d'], 'w': g['week'], 'nh': sum(fe.values()), 'res': pts - tot, 'tot': tot})
    for t, v in g['T'].items():
        hist[t].append(v)
xs = sorted(r['nh'] for r in rows); c1, c2 = xs[len(xs) // 3], xs[2 * len(xs) // 3]
out = {'games': len(rows), 'cuts': [c1, c2], 'weeks': sorted(set(r['w'] for r in rows))}
def cell(c):
    return {'n': len(c), 'mean_res': round(float(np.mean([r['res'] for r in c])), 2) if c else None,
            'over10': round(float(np.mean([r['res'] >= 10 for r in c])), 3) if c else None,
            'under10': round(float(np.mean([r['res'] <= -10 for r in c])), 3) if c else None}
out['terciles'] = [cell([r for r in rows if r['nh'] < c1]), cell([r for r in rows if c1 <= r['nh'] < c2]), cell([r for r in rows if r['nh'] >= c2])]
mid = sorted(r['d'] for r in rows)[len(rows) // 2]
for name, sub in (('early', [r for r in rows if r['d'] < mid]), ('late', [r for r in rows if r['d'] >= mid])):
    out[name] = {'hi': cell([r for r in sub if r['nh'] >= c2]), 'lo': cell([r for r in sub if r['nh'] < c1])}
json.dump(out, open(S + 'res_nfl_nh_cells535.json', 'w'), indent=1)
print(json.dumps(out))
