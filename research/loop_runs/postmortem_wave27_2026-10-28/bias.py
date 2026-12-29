import sys, json
sys.path.insert(0, '/workspace/master-betting')
from models import nba
recs = [x for x in nba.walk(nba.load()) if x[0]['date'] >= '2026-01-01']
for stat in ('points', 'rebounds', 'assists', 'threes'):
    print(stat)
    for lo, hi in ((0, 20), (20, 28), (28, 33), (33, 50)):
        b = [(r, f) for r, f in recs if lo <= f['emin'] < hi]
        if not b: continue
        a = sum(r[stat] for r, f in b) / len(b); m = sum(f[stat] for r, f in b) / len(b); l10 = sum(f[stat + '_b'] for r, f in b) / len(b)
        print('  emin %d-%d n%d actual %.2f model_mu %.2f (ratio %.3f) last10 %.2f mins_actual %.1f mins_exp %.1f' % (lo, hi, len(b), a, m, a / m, l10, sum(r['minutes'] for r, f in b) / len(b), sum(f['emin'] for r, f in b) / len(b)))
