"""Grade the Nov 10 NHL TOTAL prospective freeze (pre-registered in freeze.py docstring)."""
import json, sqlite3, math, random, sys
sys.path.insert(0, '/workspace/master-betting')
d = json.load(open('frozen.json'))
m = sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro', uri=True)
fin = {str(r[0]): r[1:] for r in m.execute("select event_id,completed,home_score,away_score from events where league='nhl' and start_utc>='2026-11-10'")}
ll = lambda p, y: -math.log(min(max(p if y else 1 - p, 1e-6), 1))
rows = []
for r in d['rows']:
    f = fin.get(str(r['event_id']))
    if not f or not f[0] or f[1] is None or r['market_mid'] is None: continue
    y = int(f[1] + f[2] > r['line'])
    rows.append(dict(g=r['event_id'], y=y, **{a: (ll(r[k], y), (r[k] - y) ** 2) for a, k in (('stale', 'p_stale'), ('fresh', 'p_fresh'), ('mkt', 'market_mid'))}))
G = {}
for r in rows: G.setdefault(r['g'], []).append(r)
def gw(a, i):  # game-weighted mean
    return sum(sum(x[a][i] for x in v) / len(v) for v in G.values()) / len(G)
def boot(a, b):
    gs = list(G); random.seed(7); bs = []
    for _ in range(2000):
        s = [random.choice(gs) for _ in gs]
        bs.append(sum(sum(x[a][0] - x[b][0] for x in G[g]) / len(G[g]) for g in s) / len(s))
    bs.sort(); return [round(bs[50], 4), round(bs[1949], 4)]
out = dict(n=len(rows), games=len(G), frozen=d['n_contracts'],
           LL={a: round(gw(a, 0), 4) for a in ('stale', 'fresh', 'mkt')}, Brier={a: round(gw(a, 1), 4) for a in ('stale', 'fresh', 'mkt')},
           fresh_minus_stale=boot('fresh', 'stale'), fresh_minus_mkt=boot('fresh', 'mkt'))
out['success'] = out['LL']['fresh'] < out['LL']['stale'] and out['LL']['fresh'] < out['LL']['mkt']
json.dump(out, open('grade.json', 'w'), indent=1); print(json.dumps(out, indent=1))
